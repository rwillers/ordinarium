import threading
import time
import uuid
from contextlib import contextmanager
from functools import wraps
from datetime import date, datetime

from flask import (
    current_app,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)

from .auth_session import login_required
from .db import close_db, get_gateway_connection
from .error_pages import render_error
from .feature_flags import FEATURE_PCO_SYNC, user_has_feature
from .pco_auth import get_valid_pco_connection
from .pco_batch_jobs import (
    BATCH_JOB_FAILED,
    claim_pco_service_sync,
    release_pco_service_sync,
    BATCH_JOB_SUCCEEDED,
    complete_pco_batch_sync_job,
    create_pco_batch_sync_job,
    fail_pco_batch_sync_job,
    get_pco_batch_sync_job,
    list_pco_batch_sync_rows,
    mark_pco_batch_sync_job_running,
    complete_pco_batch_sync_row,
    update_pco_batch_sync_job_results,
)
from .pco_client import PcoApiError, PcoAuthError
from .pco_job_errors import raise_if_retryable_pco_error, raise_if_terminal_pco_auth
from .pco_plan_operations import complete_pco_plan_operation
from .pco_store import (
    clear_service_pco_link,
    pco_connection_exists,
    update_service_pco_sync_status,
    upsert_service_pco_link,
)
from .queue_publisher import (
    QueuePublicationError,
    publish_pco_row,
    queue_publishing_is_configured,
)
from .pco_preview import preview_row, receipt, read_receipt
from .pco_sync import (
    PcoSyncError,
    create_plan,
    create_plan_time,
    fetch_plan,
    import_plan_template,
    list_plans_for_date,
    list_plan_templates,
    sync_service_plan,
)

BATCH_SYNC_LIMIT = 25
BATCH_SYNC_MODES = {"sync_linked", "link_existing", "create_new", "skip"}


def _to_text(value):
    if value is None:
        return ""
    return str(value).strip()


def _parse_service_id(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _format_pco_template(template):
    attributes = template.get("attributes") or {}
    return {
        "id": template.get("id"),
        "name": attributes.get("name") or "Untitled template",
        "item_count": attributes.get("item_count") or 0,
        "team_count": attributes.get("team_count") or 0,
        "note_count": attributes.get("note_count") or 0,
    }


def _load_batch_services(db, user_id, service_ids):
    if not service_ids:
        return {}
    placeholders = ",".join(["?"] * len(service_ids))
    today = date.today().isoformat()
    rows = db.execute(
        f"""
        select id, title, season, service_date
        from services
        where user_id=?
          and id in ({placeholders})
          and service_date is not null
          and service_date >= ?
        """,
        [user_id, *service_ids, today],
    ).fetchall()
    return {row["id"]: dict(row) for row in rows}


def _load_batch_links(db, service_ids):
    if not service_ids:
        return {}
    placeholders = ",".join(["?"] * len(service_ids))
    rows = db.execute(
        f"""
        select
          service_id,
          pco_service_type_id,
          pco_service_type_name,
          pco_plan_id,
          pco_plan_title,
          last_synced_at,
          last_sync_status,
          last_sync_error
        from service_pco_links
        where service_id in ({placeholders})
        """,
        service_ids,
    ).fetchall()
    return {row["service_id"]: dict(row) for row in rows}


def _run_service_sync(
    service_id,
    user_id,
    access_token,
    base_url,
    service_type_id,
    plan_id,
    db,
    reviewed=None,
    propagate_retryable=False,
):
    try:
        result = sync_service_plan(
            service_id,
            user_id,
            access_token,
            base_url,
            service_type_id,
            plan_id,
            sync_mode="delta",
            reviewed=reviewed,
        )
    except Exception as exc:
        if propagate_retryable:
            raise_if_retryable_pco_error(exc)
            raise_if_terminal_pco_auth(exc)
        failed_at = datetime.utcnow().isoformat()
        update_service_pco_sync_status(
            service_id,
            "failed",
            error=str(exc),
            synced_at=failed_at,
            db=db,
        )
        return False, {"synced_at": failed_at, "error": str(exc)}
    synced_at = result.get("synced_at")
    update_service_pco_sync_status(
        service_id,
        "success",
        error=None,
        synced_at=synced_at,
        db=db,
    )
    return True, {"synced_at": synced_at, "item_count": result.get("item_count", 0)}


def _summarize_batch_results(results):
    summary = {"total": len(results), "success": 0, "failed": 0, "skipped": 0}
    for row in results:
        status = row.get("status")
        if status == "success":
            summary["success"] += 1
        elif status == "failed":
            summary["failed"] += 1
        elif status == "skipped":
            summary["skipped"] += 1
    return summary


def _validate_batch_sync_payload(payload):
    raw_rows = payload.get("rows")
    if not isinstance(raw_rows, list) or not raw_rows:
        return "Select at least one upcoming service to publish."
    if len(raw_rows) > BATCH_SYNC_LIMIT:
        return f"Select up to {BATCH_SYNC_LIMIT} services at a time."
    tz_offset = _to_text(payload.get("pco_plan_tz_offset"))
    if not tz_offset:
        return "Timezone offset is required."
    try:
        int(tz_offset)
    except ValueError:
        return "Timezone offset must be an integer."
    return None


def _ordered_batch_results(raw_rows, results_by_index):
    ordered_results = []
    for index in range(len(raw_rows)):
        row_result = results_by_index.get(index)
        if not row_result:
            row_result = {
                "service_id": None,
                "mode": "",
                "status": "pending",
                "error": "",
            }
        ordered_results.append(row_result)
    return ordered_results


def _execute_pco_batch_sync(
    user_id, access_token, base_url, payload, db, on_progress=None
):
    raw_rows = payload.get("rows") or []
    default_plan_time = _to_text(payload.get("pco_plan_time")) or "10:00"
    tz_offset = _to_text(payload.get("pco_plan_tz_offset"))
    prepared = []
    results_by_index = {}

    def store_result(index, result):
        results_by_index[index] = result
        if on_progress:
            results = _ordered_batch_results(raw_rows, results_by_index)
            on_progress(results, _summarize_batch_results(results))

    for index, raw in enumerate(raw_rows):
        if not isinstance(raw, dict):
            store_result(
                index,
                {
                    "service_id": None,
                    "mode": "",
                    "status": "failed",
                    "error": "Invalid row payload.",
                },
            )
            continue
        service_id = _parse_service_id(raw.get("service_id"))
        mode = _to_text(raw.get("mode"))
        prepared_row = {
            "index": index,
            "review_revision": raw.get("review_revision"),
            "service_id": service_id,
            "mode": mode,
            "pco_service_type_id": _to_text(raw.get("pco_service_type_id")),
            "pco_service_type_name": _to_text(raw.get("pco_service_type_name")),
            "pco_plan_id": _to_text(raw.get("pco_plan_id")),
            "pco_plan_template_id": _to_text(raw.get("pco_plan_template_id")),
        }
        if not service_id:
            store_result(
                index,
                {
                    "service_id": None,
                    "mode": mode,
                    "status": "failed",
                    "error": "Service ID is required.",
                },
            )
            continue
        if mode not in BATCH_SYNC_MODES:
            store_result(
                index,
                {
                    "service_id": service_id,
                    "mode": mode,
                    "status": "failed",
                    "error": "Invalid batch mode.",
                },
            )
            continue
        prepared.append(prepared_row)

    service_ids = []
    seen_ids = set()
    for row in prepared:
        service_id = row["service_id"]
        if service_id in seen_ids:
            continue
        seen_ids.add(service_id)
        service_ids.append(service_id)

    services_by_id = _load_batch_services(db, user_id, service_ids)
    links_by_id = _load_batch_links(db, service_ids)
    duplicate_indexes = _duplicate_batch_target_indexes(
        prepared, results_by_index, services_by_id, links_by_id
    )

    for row in prepared:
        index = row["index"]
        if index in results_by_index:
            continue
        with _publication_slot(
            db,
            row["service_id"],
            row["mode"] != "skip" and row["service_id"] in services_by_id,
        ) as acquired:
            if not acquired:
                result = dict(
                    service_id=row["service_id"],
                    mode=row["mode"],
                    status="failed",
                    error=BUSY_MESSAGE,
                )
            else:
                result = _execute_pco_batch_row(
                    row,
                    user_id,
                    access_token,
                    base_url,
                    default_plan_time,
                    tz_offset,
                    db,
                    services_by_id,
                    links_by_id,
                    duplicate_indexes,
                )
                db.commit()
        store_result(index, result)

    ordered_results = []
    for index in range(len(raw_rows)):
        row_result = results_by_index.get(index)
        if not row_result:
            row_result = {
                "service_id": None,
                "mode": "",
                "status": "failed",
                "error": "Unable to process row.",
            }
        ordered_results.append(row_result)
    summary = _summarize_batch_results(ordered_results)
    return {"ok": True, "summary": summary, "results": ordered_results}


def _duplicate_batch_target_indexes(
    prepared, results_by_index, services_by_id, links_by_id
):
    target_map = {}
    duplicate_indexes = set()
    for row in prepared:
        index = row["index"]
        if index in results_by_index:
            continue
        mode = row["mode"]
        if mode == "skip":
            continue
        service = services_by_id.get(row["service_id"])
        if not service:
            continue
        target = None
        if mode == "sync_linked":
            link = links_by_id.get(row["service_id"])
            if link:
                target = (link["pco_service_type_id"], link["pco_plan_id"])
        elif mode == "link_existing":
            service_type_id = row["pco_service_type_id"]
            plan_id = row["pco_plan_id"]
            if service_type_id and plan_id:
                target = (service_type_id, plan_id)
        if not target:
            continue
        target_map.setdefault(target, []).append(index)
    for indexes in target_map.values():
        if len(indexes) > 1:
            duplicate_indexes.update(indexes)
    return duplicate_indexes


def _execute_pco_batch_row(
    row,
    user_id,
    access_token,
    base_url,
    default_plan_time,
    tz_offset,
    db,
    services_by_id,
    links_by_id,
    duplicate_indexes,
    *,
    propagate_retryable=False,
    durable_plan_context=None,
):
    service_id = row["service_id"]
    mode = row["mode"]
    service = services_by_id.get(service_id)
    service_title = ""
    service_date = ""
    if service:
        service_title = (
            _to_text(service.get("title")) or f"Service {service['service_date']}"
        )
        service_date = _to_text(service.get("service_date"))
    result = {
        "service_id": service_id,
        "service_title": service_title,
        "service_date": service_date,
        "mode": mode,
    }
    if mode == "skip":
        result["status"] = "skipped"
        return result
    if not service:
        result["status"] = "failed"
        result["error"] = "Service not found or is not upcoming."
        return result
    if row["index"] in duplicate_indexes:
        result["status"] = "failed"
        result["error"] = (
            "Multiple rows target the same Planning Center plan in this batch."
        )
        return result
    if mode not in BATCH_SYNC_MODES:
        return dict(
            result, status="failed", error="This action has been retired. Review again."
        )
    reviewed = {}
    if row.get("review_revision"):
        try:
            latest = preview_row(db, user_id, row, base_url, access_token, reviewed)
        except (PcoApiError, PcoSyncError) as exc:
            if propagate_retryable:
                raise_if_retryable_pco_error(exc)
            return dict(
                result,
                status="failed",
                error="Unable to verify the reviewed plan. Review again.",
            )
        if latest["revision"] != row["review_revision"]:
            return dict(
                result,
                status="failed",
                error="Service or plan changed after review. Review again.",
            )
    if mode == "sync_linked":
        return _execute_pco_linked_batch_row(
            result,
            service_id,
            user_id,
            access_token,
            base_url,
            db,
            links_by_id,
            reviewed=reviewed,
            propagate_retryable=propagate_retryable,
        )

    service_type_id = row["pco_service_type_id"]
    if not service_type_id:
        result["status"] = "failed"
        result["error"] = "PCO service type is required."
        return result
    service_type_name = row["pco_service_type_name"] or None
    plan_id = None
    plan_title = None
    if mode == "link_existing":
        plan_id, plan_title, error = _resolve_existing_pco_plan(
            base_url,
            access_token,
            service_type_id,
            row["pco_plan_id"],
            propagate_retryable=propagate_retryable,
        )
        if error:
            result["status"] = "failed"
            result["error"] = error
            return result
    if mode == "create_new":
        if durable_plan_context is not None:
            values = {
                "service_type_id": service_type_id,
                "service_type_name": service_type_name,
                "plan_title": service_title or f"Service {service['service_date']}",
                "plan_date": service["service_date"],
                "plan_time": default_plan_time,
                "timezone_offset": tz_offset,
                "template_id": row["pco_plan_template_id"] or None,
                "series_title": _to_text(service.get("season")) or None,
            }
            plan_id, plan_title, operation_id = complete_pco_plan_operation(
                db=db,
                user_id=user_id,
                service_id=service_id,
                access_token=access_token,
                base_url=base_url,
                values=values,
            )
            durable_plan_context["plan_operation_id"] = operation_id
        else:
            plan_id, plan_title, error = _create_pco_plan_for_batch_row(
                base_url,
                access_token,
                service_type_id,
                service_title,
                service,
                default_plan_time,
                tz_offset,
                row["pco_plan_template_id"],
                propagate_retryable=propagate_retryable,
            )
            if error:
                result["status"] = "failed"
                result["error"] = error
                return result
    upsert_service_pco_link(
        service_id,
        service_type_id,
        plan_id,
        pco_service_type_name=service_type_name,
        pco_plan_title=plan_title,
        db=db,
    )
    links_by_id[service_id] = {
        "service_id": service_id,
        "pco_service_type_id": service_type_id,
        "pco_service_type_name": service_type_name,
        "pco_plan_id": plan_id,
        "pco_plan_title": plan_title,
    }
    ok, sync_data = _run_service_sync(
        service_id,
        user_id,
        access_token,
        base_url,
        service_type_id,
        plan_id,
        db,
        reviewed=reviewed,
        propagate_retryable=propagate_retryable,
    )
    result.update(
        {
            "pco_service_type_id": service_type_id,
            "pco_service_type_name": service_type_name,
            "pco_plan_id": plan_id,
            "pco_plan_title": plan_title,
            "synced_at": sync_data.get("synced_at"),
        }
    )
    if ok:
        result["status"] = "success"
        return result
    result["status"] = "failed"
    result["error"] = sync_data.get("error") or "Publication failed."
    return result


def _execute_pco_linked_batch_row(
    result,
    service_id,
    user_id,
    access_token,
    base_url,
    db,
    links_by_id,
    *,
    reviewed=None,
    propagate_retryable=False,
):
    link = links_by_id.get(service_id)
    if not link:
        result["status"] = "failed"
        result["error"] = "Planning Center plan not linked."
        return result
    ok, sync_data = _run_service_sync(
        service_id,
        user_id,
        access_token,
        base_url,
        link["pco_service_type_id"],
        link["pco_plan_id"],
        db,
        reviewed=reviewed,
        propagate_retryable=propagate_retryable,
    )
    result.update(
        {
            "pco_service_type_id": link["pco_service_type_id"],
            "pco_service_type_name": link.get("pco_service_type_name"),
            "pco_plan_id": link["pco_plan_id"],
            "pco_plan_title": link.get("pco_plan_title"),
            "synced_at": sync_data.get("synced_at"),
        }
    )
    if ok:
        result["status"] = "success"
        return result
    result["status"] = "failed"
    result["error"] = sync_data.get("error") or "Publication failed."
    return result


def _resolve_existing_pco_plan(
    base_url, access_token, service_type_id, plan_id, *, propagate_retryable=False
):
    if not plan_id:
        return None, None, "PCO plan is required for link existing mode."
    try:
        plan = fetch_plan(base_url, access_token, service_type_id, plan_id)
    except PcoApiError as exc:
        if propagate_retryable:
            raise_if_retryable_pco_error(exc)
            raise_if_terminal_pco_auth(exc)
        return None, None, str(exc)
    plan_data = plan.get("data") if plan else None
    if not plan_data:
        return None, None, "PCO plan not found."
    return plan_id, (plan_data.get("attributes") or {}).get("title"), None


def _create_pco_plan_for_batch_row(
    base_url,
    access_token,
    service_type_id,
    service_title,
    service,
    default_plan_time,
    tz_offset,
    plan_template_id=None,
    *,
    propagate_retryable=False,
):
    create_title = service_title or f"Service {service['service_date']}"
    create_date = service["service_date"]
    series_title = _to_text(service.get("season")) or None
    try:
        created = create_plan(
            base_url,
            access_token,
            service_type_id,
            create_title,
            create_date,
            series_title,
        )
    except PcoApiError as exc:
        if propagate_retryable:
            raise_if_retryable_pco_error(exc)
            raise_if_terminal_pco_auth(exc)
        return None, None, str(exc)
    plan_data = created.get("data") if created else None
    if not plan_data:
        return None, None, "PCO plan creation failed."
    plan_id = _to_text(plan_data.get("id"))
    plan_title = (plan_data.get("attributes") or {}).get("title")
    if not plan_id:
        return None, None, "PCO plan creation failed."
    try:
        create_plan_time(
            base_url,
            access_token,
            service_type_id,
            plan_id,
            create_date,
            default_plan_time,
            tz_offset,
        )
    except (PcoApiError, PcoSyncError) as exc:
        if propagate_retryable:
            raise_if_retryable_pco_error(exc)
            raise_if_terminal_pco_auth(exc)
        return None, None, str(exc)
    if plan_template_id:
        try:
            import_plan_template(
                base_url,
                access_token,
                service_type_id,
                plan_id,
                plan_template_id,
            )
        except PcoApiError as exc:
            if propagate_retryable:
                raise_if_retryable_pco_error(exc)
                raise_if_terminal_pco_auth(exc)
            return None, None, str(exc)
    return plan_id, plan_title, None


def _start_pco_batch_sync_worker(app, job_id, user_id):
    thread = threading.Thread(
        target=_run_pco_batch_sync_worker,
        args=(app, job_id, user_id),
        daemon=True,
    )
    thread.start()


def _run_pco_batch_sync_worker(app, job_id, user_id):
    with app.app_context():
        db = get_gateway_connection()
        try:
            job = get_pco_batch_sync_job(job_id, user_id, db=db)
            if not job:
                return
            mark_pco_batch_sync_job_running(job_id, db=db)
            db.commit()
            connection = get_valid_pco_connection(user_id, db)
            if not connection:
                raise PcoAuthError("Planning Center is not connected.")

            durable_rows = list_pco_batch_sync_rows(job_id, db=db)
            row_ids_by_index = {row["row_index"]: row["id"] for row in durable_rows}

            def on_progress(results, summary):
                for row_index, result in enumerate(results):
                    status = result.get("status")
                    row_id = row_ids_by_index.get(row_index)
                    if not row_id or status not in {"success", "failed", "skipped"}:
                        continue
                    complete_pco_batch_sync_row(
                        job_id,
                        row_id,
                        status,
                        result,
                        db=db,
                    )
                update_pco_batch_sync_job_results(job_id, results, summary, db=db)
                db.commit()

            payload = _execute_pco_batch_sync(
                user_id,
                connection["access_token"],
                app.config.get("PCO_API_BASE"),
                job["request_payload"],
                db,
                on_progress=on_progress,
            )
            complete_pco_batch_sync_job(
                job_id,
                payload["results"],
                payload["summary"],
                db=db,
            )
            db.commit()
        except Exception as exc:
            fail_pco_batch_sync_job(job_id, exc, db=db)
            db.commit()
        finally:
            close_db(None)


BUSY_MESSAGE = (
    "This service is already being published. Wait for it to finish, then review again."
)


@contextmanager
def _publication_slot(db, service_id, needed=True):
    """Use the same per-service lock as the queue worker for interactive writes."""
    if not needed:
        yield True
        return
    token = uuid.uuid4().hex
    acquired = claim_pco_service_sync(service_id, token, int(time.time()) + 180, db=db)
    db.commit()
    try:
        yield acquired
    finally:
        if acquired:
            release_pco_service_sync(service_id, token, db=db)
            db.commit()


def register_service_pco_routes(bp):
    def _pco_feature_enabled():
        return user_has_feature(g.user, FEATURE_PCO_SYNC)

    def publication_access(view):
        @wraps(view)
        def guarded(service_id):
            if not _pco_feature_enabled():
                return render_error("Not found.", 404)
            db = get_gateway_connection()
            owner = db.execute(
                "select id from services where id=? and user_id=? limit 1",
                (service_id, g.user["id"]),
            ).fetchone()
            if not owner:
                return render_error("Service not found.", 404)
            needs_lock = request.endpoint != "main.service_pco_sync" or bool(
                request.form.get("review_token")
            )
            with _publication_slot(db, service_id, needs_lock) as acquired:
                if not acquired:
                    if request.accept_mimetypes.best == "application/json":
                        return jsonify(ok=False, error=BUSY_MESSAGE), 409
                    return render_error(BUSY_MESSAGE, 409)
                return view(service_id, db)

        return guarded

    @bp.route("/service/<int:service_id>/pco/link", methods=["POST"])
    @login_required
    @publication_access
    def service_pco_link(service_id, db):
        try:
            connection = get_valid_pco_connection(g.user["id"], db)
        except PcoAuthError as exc:
            return render_error(str(exc), 400)
        if not connection:
            return render_error("Planning Center is not connected.", 400)
        mode = request.form.get("mode", "existing")
        service_type_id = request.form.get("pco_service_type_id")
        if not service_type_id:
            return render_error("PCO service type is required.", 400)
        base_url = current_app.config.get("PCO_API_BASE")
        if mode == "create":
            plan_title = request.form.get("pco_plan_title")
            plan_date = request.form.get("pco_plan_date")
            plan_time = request.form.get("pco_plan_time")
            tz_offset = request.form.get("pco_plan_tz_offset")
            series_title = request.form.get("pco_series_title")
            plan_template_id = _to_text(request.form.get("pco_plan_template_id"))
            if not plan_title:
                return render_error("Plan title is required.", 400)
            if not plan_date:
                return render_error("Plan date is required.", 400)
            if not plan_time:
                return render_error("Plan time is required.", 400)
            try:
                created = create_plan(
                    base_url,
                    connection["access_token"],
                    service_type_id,
                    plan_title,
                    plan_date,
                    series_title,
                )
            except PcoApiError as exc:
                return render_error(str(exc), 400)
            plan_data = created.get("data") if created else None
            if not plan_data:
                return render_error("PCO plan creation failed.", 400)
            plan_id = plan_data.get("id")
            plan_title = (plan_data.get("attributes") or {}).get("title")
            service_type_name = request.form.get("pco_service_type_name")
            try:
                create_plan_time(
                    base_url,
                    connection["access_token"],
                    service_type_id,
                    plan_id,
                    plan_date,
                    plan_time,
                    tz_offset,
                )
            except (PcoApiError, PcoSyncError) as exc:
                return render_error(str(exc), 400)
            if plan_template_id:
                try:
                    import_plan_template(
                        base_url,
                        connection["access_token"],
                        service_type_id,
                        plan_id,
                        plan_template_id,
                    )
                except PcoApiError as exc:
                    return render_error(str(exc), 400)
        else:
            plan_id = request.form.get("pco_plan_id")
            if not plan_id:
                return render_error("PCO plan ID is required.", 400)
            try:
                plan = fetch_plan(
                    base_url,
                    connection["access_token"],
                    service_type_id,
                    plan_id,
                )
            except PcoApiError as exc:
                return render_error(str(exc), 400)
            plan_data = plan.get("data") if plan else None
            if not plan_data:
                return render_error("PCO plan not found.", 404)
            plan_title = (plan_data.get("attributes") or {}).get("title")
            service_type_name = request.form.get("pco_service_type_name")
        upsert_service_pco_link(
            service_id,
            service_type_id,
            plan_id,
            pco_service_type_name=service_type_name,
            pco_plan_title=plan_title,
            db=db,
        )
        db.commit()
        flash("Planning Center plan linked.", "success")
        return redirect(url_for("main.service", service_id=service_id))

    @bp.route("/service/<int:service_id>/pco/unlink", methods=["POST"])
    @login_required
    @publication_access
    def service_pco_unlink(service_id, db):
        clear_service_pco_link(service_id, db=db)
        db.commit()
        flash("Planning Center link removed.", "success")
        return redirect(url_for("main.service", service_id=service_id))

    @bp.route("/service/<int:service_id>/pco/plans")
    @login_required
    def service_pco_plans(service_id):
        if not _pco_feature_enabled():
            return jsonify({"ok": False, "error": "Not found."}), 404
        db = get_gateway_connection()
        service_row = db.execute(
            "select id, service_date from services where id=? and user_id=? limit 1",
            (service_id, g.user["id"]),
        ).fetchone()
        if not service_row:
            return jsonify({"ok": False, "error": "Service not found."}), 404
        if not service_row["service_date"]:
            return (
                jsonify(
                    {
                        "ok": False,
                        "error": "Service date is required to load plans.",
                    }
                ),
                400,
            )
        service_type_id = request.args.get("service_type_id")
        if not service_type_id:
            return (
                jsonify({"ok": False, "error": "Service type is required."}),
                400,
            )
        try:
            connection = get_valid_pco_connection(g.user["id"], db)
        except PcoAuthError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        if not connection:
            return (
                jsonify({"ok": False, "error": "Planning Center not connected."}),
                400,
            )
        try:
            plans = list_plans_for_date(
                current_app.config.get("PCO_API_BASE"),
                connection["access_token"],
                service_type_id,
                service_row["service_date"],
            )
        except PcoApiError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        return jsonify({"ok": True, "plans": plans})

    @bp.route("/service/<int:service_id>/pco/templates")
    @login_required
    def service_pco_templates(service_id):
        if not _pco_feature_enabled():
            return jsonify({"ok": False, "error": "Not found."}), 404
        db = get_gateway_connection()
        service_row = db.execute(
            "select id from services where id=? and user_id=? limit 1",
            (service_id, g.user["id"]),
        ).fetchone()
        if not service_row:
            return jsonify({"ok": False, "error": "Service not found."}), 404
        service_type_id = request.args.get("service_type_id")
        if not service_type_id:
            return (
                jsonify({"ok": False, "error": "Service type is required."}),
                400,
            )
        try:
            connection = get_valid_pco_connection(g.user["id"], db)
        except PcoAuthError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        if not connection:
            return (
                jsonify({"ok": False, "error": "Planning Center not connected."}),
                400,
            )
        try:
            templates = list_plan_templates(
                current_app.config.get("PCO_API_BASE"),
                connection["access_token"],
                service_type_id,
            )
        except PcoApiError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        return jsonify(
            {"ok": True, "templates": [_format_pco_template(row) for row in templates]}
        )

    @bp.route("/service/<int:service_id>/pco/sync", methods=["POST"])
    @login_required
    @publication_access
    def service_pco_sync(service_id, db):
        wants_json = "application/json" in request.headers.get("Accept", "")
        try:
            connection = get_valid_pco_connection(g.user["id"], db)
        except PcoAuthError as exc:
            if wants_json:
                return (
                    jsonify(
                        {
                            "ok": False,
                            "sync_status": "failed",
                            "error": str(exc),
                        }
                    ),
                    400,
                )
            return render_error(str(exc), 400)
        if not connection:
            if wants_json:
                return (
                    jsonify(
                        {
                            "ok": False,
                            "sync_status": "failed",
                            "error": "Planning Center is not connected.",
                        }
                    ),
                    400,
                )
            return render_error("Planning Center is not connected.", 400)
        link = db.execute(
            "select * from service_pco_links where service_id=? limit 1",
            (service_id,),
        ).fetchone()
        if not link:
            if wants_json:
                return (
                    jsonify(
                        {
                            "ok": False,
                            "sync_status": "failed",
                            "error": "Planning Center plan not linked.",
                        }
                    ),
                    400,
                )
            return render_error("Planning Center plan not linked.", 400)
        sync_mode = request.form.get("pco_sync_mode") or "delta"
        modes = {
            "delta": "sync_linked",
            "reset": "reset_linked",
        }
        if sync_mode not in modes:
            return render_error("Unknown publication action.", 400)
        row = {"service_id": service_id, "mode": modes[sync_mode]}
        try:
            reviewed = {}
            preview = preview_row(
                db,
                g.user["id"],
                row,
                current_app.config["PCO_API_BASE"],
                connection["access_token"],
                reviewed,
            )
        except (PcoApiError, PcoSyncError, PcoAuthError):
            if wants_json:
                return (
                    jsonify(ok=False, error="Could not preview this plan. Try again."),
                    400,
                )
            return render_error("Could not preview this plan. Try again.", 400)
        token = request.form.get("review_token")
        confirmed = request.form.get("confirm_removals") == "yes"
        if not token or read_receipt(token, g.user["id"], row, confirmed) != [
            preview["revision"]
        ]:
            fresh = receipt(g.user["id"], row, [preview])
            if wants_json:
                return jsonify(
                    ok=True, preview=preview, review_token=fresh, changed=bool(token)
                )
            return render_template(
                "pco_review.html",
                service_id=service_id,
                mode=sync_mode,
                review_token=fresh,
                previews=[preview],
                changed=bool(token),
            )
        try:
            result = sync_service_plan(
                service_id,
                g.user["id"],
                connection["access_token"],
                current_app.config.get("PCO_API_BASE"),
                link["pco_service_type_id"],
                link["pco_plan_id"],
                sync_mode=sync_mode,
                reviewed=reviewed,
            )
        except PcoAuthError as exc:
            failed_at = datetime.utcnow().isoformat()
            update_service_pco_sync_status(
                service_id, "failed", error=str(exc), synced_at=failed_at, db=db
            )
            db.commit()
            if wants_json:
                return (
                    jsonify(
                        {
                            "ok": False,
                            "sync_status": "failed",
                            "synced_at": failed_at,
                            "error": str(exc),
                        }
                    ),
                    400,
                )
            return render_error("PCO authorization failed.", 400)
        except Exception as exc:
            failed_at = datetime.utcnow().isoformat()
            update_service_pco_sync_status(
                service_id, "failed", error=str(exc), synced_at=failed_at, db=db
            )
            db.commit()
            if wants_json:
                return (
                    jsonify(
                        {
                            "ok": False,
                            "sync_status": "failed",
                            "synced_at": failed_at,
                            "error": str(exc),
                        }
                    ),
                    400,
                )
            return render_error("Publication failed.", 400)
        update_service_pco_sync_status(
            service_id, "success", error=None, synced_at=result.get("synced_at"), db=db
        )
        db.commit()
        if wants_json:
            return jsonify(
                {
                    "ok": True,
                    "sync_status": "success",
                    "synced_at": result.get("synced_at"),
                }
            )
        flash("Published to Planning Center.", "success")
        return redirect(url_for("main.service", service_id=service_id))

    @bp.route("/services/pco/batch-sync", methods=["POST"])
    @login_required
    def services_pco_batch_sync():
        if not _pco_feature_enabled():
            return jsonify({"ok": False, "error": "Not found."}), 404
        db = get_gateway_connection()
        queued_mode = queue_publishing_is_configured()
        if queued_mode:
            connected = pco_connection_exists(g.user["id"], db=db)
        else:
            try:
                connected = get_valid_pco_connection(g.user["id"], db)
            except PcoAuthError:
                return (
                    jsonify(
                        {
                            "ok": False,
                            "error": "Planning Center authorization failed.",
                        }
                    ),
                    400,
                )
        if not connected:
            return (
                jsonify({"ok": False, "error": "Planning Center is not connected."}),
                400,
            )
        payload = request.get_json(silent=True) or {}
        error = _validate_batch_sync_payload(payload)
        if error:
            return jsonify({"ok": False, "error": error}), 400
        token = payload.pop("review_token", None)
        confirmed = payload.pop("confirm_removals", False) is True
        rows = payload["rows"]
        if any(
            not isinstance(row, dict) or row.get("mode") not in BATCH_SYNC_MODES
            for row in rows
        ):
            return jsonify(ok=False, error="Invalid batch action."), 400
        active = [row for row in rows if row["mode"] != "skip"]
        if active and not token:
            ids = [_parse_service_id(row.get("service_id")) for row in active]
            if not all(ids) or len(set(ids)) != len(ids):
                return jsonify(ok=False, error="Select each service only once."), 400
            services = _load_batch_services(db, g.user["id"], ids)
            if len(services) != len(ids):
                return (
                    jsonify(ok=False, error="Service not found or is not upcoming."),
                    400,
                )
            prepared = [
                dict(
                    row,
                    index=i,
                    service_id=ids[i],
                    pco_service_type_id=_to_text(row.get("pco_service_type_id")),
                    pco_plan_id=_to_text(row.get("pco_plan_id")),
                )
                for i, row in enumerate(active)
            ]
            if _duplicate_batch_target_indexes(
                prepared, {}, services, _load_batch_links(db, ids)
            ):
                return (
                    jsonify(
                        ok=False,
                        error="Multiple rows target the same Planning Center plan.",
                    ),
                    400,
                )
            try:
                connection = (
                    get_valid_pco_connection(g.user["id"], db)
                    if queued_mode
                    else connected
                )
                if not connection:
                    return (
                        jsonify(ok=False, error="Connect Planning Center first."),
                        400,
                    )
                previews = [
                    preview_row(
                        db,
                        g.user["id"],
                        row,
                        current_app.config["PCO_API_BASE"],
                        connection["access_token"],
                    )
                    for row in prepared
                ]
            except (PcoAuthError, PcoApiError, PcoSyncError):
                return (
                    jsonify(
                        ok=False,
                        error="Could not preview all plans. Check your selections and try again.",
                    ),
                    400,
                )
            return jsonify(
                ok=True,
                review_token=receipt(g.user["id"], payload, previews),
                review_html=render_template("_pco_changes.html", previews=previews),
                destructive=any(p["destructive"] for p in previews),
            )
        if active:
            revisions = read_receipt(token, g.user["id"], payload, confirmed)
            if not revisions or len(revisions) != len(active):
                return (
                    jsonify(
                        ok=False,
                        error="Review these plans again and confirm any overwrites or removals.",
                    ),
                    409,
                )
            for row, revision in zip(active, revisions):
                row["review_revision"] = revision
        job_id = create_pco_batch_sync_job(g.user["id"], payload, db=db)
        db.commit()
        if queued_mode:
            publication_failed = False
            for row in list_pco_batch_sync_rows(job_id, db=db):
                try:
                    publish_pco_row(
                        job_id=job_id,
                        row_id=row["id"],
                        user_id=g.user["id"],
                    )
                except QueuePublicationError:
                    publication_failed = True
            if publication_failed:
                current_app.logger.warning(
                    "One or more PCO batch rows await queue reconciliation.",
                    extra={"job_id": job_id},
                )
        else:
            _start_pco_batch_sync_worker(
                current_app._get_current_object(), job_id, g.user["id"]
            )
        return (
            jsonify(
                {
                    "ok": True,
                    "job_id": job_id,
                    "status": "queued",
                    "status_url": url_for(
                        "main.services_pco_batch_sync_status", job_id=job_id
                    ),
                    "poll_after_ms": 1000,
                }
            ),
            202,
        )

    @bp.route("/services/pco/batch-sync/<job_id>")
    @login_required
    def services_pco_batch_sync_status(job_id):
        if not _pco_feature_enabled():
            return jsonify({"ok": False, "error": "Not found."}), 404
        job = get_pco_batch_sync_job(job_id, g.user["id"], db=get_gateway_connection())
        if not job:
            return jsonify({"ok": False, "error": "Publication job not found."}), 404
        return jsonify(
            {
                "ok": job["status"] in {BATCH_JOB_SUCCEEDED, BATCH_JOB_FAILED},
                "job_id": job["id"],
                "status": job["status"],
                "summary": job["summary"],
                "results": job["results"],
                "error": job["error"],
                "created_at": job["created_at"],
                "updated_at": job["updated_at"],
                "completed_at": job["completed_at"],
                "poll_after_ms": 1000,
            }
        )
