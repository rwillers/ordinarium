import hashlib
import json
import uuid
from datetime import date

from flask import current_app, flash, g, redirect, render_template, request, url_for

from .plan_access import plan_owner
from .auth_session import login_required
from .planning_defaults import (
    active_parish,
    personal_settings,
    preview_choices,
    template_choices,
    resolve_request_defaults,
    template_settings,
)
from .planning_time import ScheduleError, validate_schedule
from .special import TITLES
from . import pastoral
from .special_dates import configure, selection, special_key
from .db import get_database_gateway
from .error_pages import render_error
from .liturgical_calendar import resolve_observance, resolve_season
from .service_defaults import DEFAULT_RITE, OFFERTORY_DEFAULT_PREFIX
from .service_planning import build_plan_context
from .service_formatting import format_services
from .offices import OFFICES, office_title
from .service_options import load_rite_options
from .feature_flags import FEATURE_PCO_SYNC, user_has_feature
from .service_history import (
    archive_services,
    checkpoint,
    deleted_services,
    history_context,
)
from .service_copy import (
    create_service_from_copy,
    load_service_copy_source,
    configuration_statements,
    template_configuration,
    COPY_FIELDS,
    REUSABLE,
    service_copy_rite,
)
from .service_store import (
    blank_service_payload,
    create_service,
    load_service_payload,
    load_service_for_text,
)
from .text_rendering import build_rendered_ordinaries
from .pco_auth import get_valid_pco_connection
from .pco_sync_status import resolve_pco_sync_state
from .pco_store import get_service_pco_link
from .pco_sync import list_service_types
from .infrastructure import DatabaseStatement
from .user_settings import resolve_user_settings


def render_copy_interruption(
    completed, batch, targets, current, fields, service_id, template_id, source_name
):
    rows = {row["id"]: row for row in current or []}
    statuses = {}
    retry = []
    for target in batch:
        row = rows.get(target["id"])
        previous = target["payload"]
        if current is None:
            status = "Unconfirmed"
        elif (
            not row
            or (row["rite"] or DEFAULT_RITE) != (previous["rite"] or DEFAULT_RITE)
            or not row["service_date"]
            or row["service_date"] < date.today().isoformat()
        ):
            status = "No longer eligible"
        else:
            status = (
                "Changed elsewhere"
                if row["revision"] != previous["revision"]
                else "Not applied"
            )
            retry.append(target)
        statuses.setdefault(status, []).append(target)
    pending = targets[len(completed) + len(batch) :]
    if pending:
        statuses["Not attempted"] = pending
        retry.extend(pending)
    return render_template(
        "copy_interrupted.html",
        completed=completed,
        total=len(targets),
        statuses=statuses,
        retry=retry,
        fields=fields,
        service_id=service_id,
        template_id=template_id,
        source_name=source_name,
    ), (
        409
        if "Changed elsewhere" in statuses or "No longer eligible" in statuses
        else 503
    )


def register_service_overview_routes(bp):
    @bp.context_processor
    def copy_options():
        return dict(copy_fields=COPY_FIELDS, reusable_fields=REUSABLE)

    @bp.post("/services/templates")
    @login_required
    def save_service_template():
        db = get_database_gateway()
        owner = g.user["id"]
        name = request.form.get("name", "").strip()
        if not name or len(name) > 80:
            return render_error("Enter a template name of up to 80 characters.", 400)
        source = load_service_copy_source(
            db, request.form.get("source_id", type=int), owner
        )
        if not source:
            return render_error("Service not found.", 404)
        rite = service_copy_rite(source)
        if db.fetch_one(
            "select id from service_templates where user_id=? and rite=? and name=?",
            (owner, rite, name),
        ):
            return render_error(
                "A template with this name already exists for this rite.", 409
            )
        config = template_configuration(source)
        try:
            prefs = template_settings(request.form)
        except ValueError as exc:
            return render_error(str(exc), 400)
        if any(k.startswith("pco_") for k in prefs):
            return render_error(
                "Set Planning Center suggestions through template preferences.", 400
            )
        if prefs:
            config["settings"] = prefs
        db.execute(
            "insert into service_templates (id,user_id,name,rite,configuration) values (?,?,?,?,?)",
            (
                uuid.uuid4().hex,
                owner,
                name,
                rite,
                json.dumps(config),
            ),
        )
        return redirect(url_for("main.services", _anchor="templates"))

    @bp.post("/services/templates/<template_id>")
    @login_required
    def manage_service_template(template_id):
        db = get_database_gateway()
        owner = g.user["id"]
        params = (owner, template_id)
        template = db.fetch_one(
            "select rite,configuration from service_templates where user_id=? and id=?",
            params,
        )
        if not template:
            return render_error("Template not found.", 404)
        action = request.form.get("action")
        if action == "delete":
            db.execute("delete from service_templates where user_id=? and id=?", params)
        elif action in ("default", "clear"):
            statements = []
            if action == "default" and special_key(
                json.loads(template["configuration"])
            ):
                return render_error(
                    "Use this template on its appointed date. Your usual Eucharist template stays the same.",
                    400,
                )
            if action == "default":
                statements.append(
                    DatabaseStatement(
                        "update service_templates set is_default=0 where user_id=? and rite=?",
                        (owner, template["rite"]),
                    )
                )
            statements.append(
                DatabaseStatement(
                    "update service_templates set is_default=? where user_id=? and id=?",
                    (int(action == "default"), *params),
                )
            )
            db.batch(statements)
        else:
            return render_error("Unknown template action.", 400)
        return redirect(url_for("main.services", _anchor="templates"))

    @bp.route("/services")
    @login_required
    def services():
        db = get_database_gateway()
        rite_options = load_rite_options()
        user_settings = resolve_user_settings(g.user, rite_options)
        today = date.today().isoformat()
        current_services = db.fetch_all(
            "select id, title, season, service_date, rite, planning_metadata, observance_handle, updated_at, json_extract(service_option_values, '$.\"special.rite\"') as special from services where user_id=? and service_date is not null and service_date >= ? order by service_date asc, json_extract(planning_metadata,'$.time'), id",
            (g.user["id"], today),
        )
        past_services = db.fetch_all(
            "select id, title, season, service_date, rite, planning_metadata, observance_handle, json_extract(service_option_values, '$.\"special.rite\"') as special from services where user_id=? and service_date is not null and service_date < ? order by service_date desc",
            (g.user["id"], today),
        )
        copy_services = db.fetch_all(
            "select id, title, season, service_date, rite, planning_metadata, observance_handle, json_extract(service_option_values, '$.\"special.rite\"') as special from services where user_id=? order by service_date desc",
            (g.user["id"],),
        )
        formatted_current_services = format_services(current_services)
        pco_enabled = user_has_feature(g.user, FEATURE_PCO_SYNC)
        pco_connection = None
        pco_service_types = []
        pco_links = {}
        if pco_enabled:
            try:
                pco_connection = get_valid_pco_connection(g.user["id"], db)
            except Exception:
                pco_connection = None
            if pco_connection:
                try:
                    pco_service_types = list_service_types(
                        current_app.config.get("PCO_API_BASE"),
                        pco_connection["access_token"],
                    )
                except Exception:
                    pco_service_types = []
            if formatted_current_services:
                current_ids = [row["id"] for row in formatted_current_services]
                placeholders = ",".join(["?"] * len(current_ids))
                rows = db.fetch_all(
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
                    current_ids,
                )
                pco_links = {row["service_id"]: dict(row) for row in rows}
            for service in formatted_current_services:
                if not pco_connection:
                    service["pco_status"] = {
                        "state": "disconnected",
                        "icon_state": "unlinked",
                        "label": "Not connected",
                    }
                    continue
                pco_link = pco_links.get(service["id"])
                if not pco_link:
                    service["pco_status"] = {
                        "state": "unlinked",
                        "icon_state": "unlinked",
                        "label": "Not linked",
                    }
                    continue
                sync_state = resolve_pco_sync_state(
                    service.get("updated_at"),
                    pco_link.get("last_synced_at"),
                    pco_link.get("last_sync_status"),
                )
                status_label = "Published"
                status_icon = "synced"
                if sync_state == "failed":
                    status_label = "Publication failed"
                    status_icon = "unsynced"
                elif sync_state == "unsynced":
                    status_label = "Unpublished changes"
                    status_icon = "unsynced"
                service["pco_status"] = {
                    "state": sync_state,
                    "icon_state": status_icon,
                    "label": status_label,
                }

        choices = template_choices(db, g.user["id"])
        for item in choices:
            item["special"] = special_key(json.loads(item["configuration"]))
            item["rite_label"] = TITLES.get(item["special"], item["rite"])
        parish = active_parish(db, g.user["id"])
        return render_template(
            "services.html",
            deleted_services=deleted_services(db, g.user["id"]),
            current_services=formatted_current_services,
            past_services=format_services(past_services),
            copy_services=format_services(copy_services),
            service_templates=choices,
            parish=parish,
            planning_previews=preview_choices(
                choices, personal_settings(db, g.user["id"]), parish, rite_options
            ),
            default_rite=user_settings["default_rite"],
            default_service_time=user_settings["default_service_time"],
            rite_options=rite_options,
            pco_enabled=pco_enabled,
            pco_connected=bool(pco_connection) if pco_enabled else False,
            pco_service_types=pco_service_types,
            pco_links=pco_links,
        )

    def _create_service_from_request():
        db = get_database_gateway()
        rite_options = load_rite_options()
        user_settings = resolve_user_settings(g.user, rite_options)
        rite = user_settings["default_rite"]
        if request.method != "POST":
            return redirect(url_for("main.services"))

        def normalize_value(value):
            if value is None:
                return None
            value = value.strip()
            return value or None

        mode = request.form.get("mode", "defaults")
        add_mode = request.form.get("add_mode", "single")
        rite = request.form.get("rite") or user_settings["default_rite"]
        rite, requested = selection(rite)
        if rite not in rite_options:
            return render_error("Choose a supported rite.", 400)

        fields = REUSABLE
        if mode not in ("defaults", "copy", "template"):
            return render_error("Invalid service mode.", 400)
        try:
            source_copy, metadata = resolve_request_defaults(
                db, g.user["id"], rite, request.form
            )
        except ValueError as exc:
            return render_error(str(exc), 404 if "not found" in str(exc) else 400)

        if mode == "copy":
            fields = request.form.getlist("fields") or (
                [] if request.form.get("selective") else list(REUSABLE)
            )
            if not fields or not set(fields).issubset(COPY_FIELDS):
                return render_error("Select what to copy.", 400)
            raw_source_id = request.form.get("from_service_id")
            try:
                source_id = int(raw_source_id)
            except (TypeError, ValueError):
                source_id = None
            if not source_id:
                return render_error("Select a service to copy.", 400)
            source_copy = load_service_copy_source(db, source_id, g.user["id"])
            if not source_copy:
                return render_error("Service not found.", 404)
            if service_copy_rite(source_copy) != rite:
                return render_error("Service rite does not match.", 400)

        def build_base_payload(raw_date, handle):
            if not raw_date:
                return None, "Service date is required."
            try:
                parsed_date = date.fromisoformat(raw_date)
            except ValueError:
                return None, "Invalid service date."
            schedule = dict(metadata)
            try:
                validate_schedule(raw_date, schedule)
            except ValueError as exc:
                return None, str(exc)
            observance = resolve_observance(parsed_date, handle)
            if handle and (not observance or observance.handle != handle):
                return None, "Choose an available observance for the service date."
            title = None
            observance_handle = None
            if observance:
                observance_handle = observance.handle
                title = observance.name or observance.alternative_name or ""
            if rite in OFFICES:
                title = office_title(rite, observance)
            payload = {
                "rite": rite,
                "service_date": raw_date,
                "planning_metadata": schedule,
                "season": resolve_season(parsed_date),
                "observance_handle": observance_handle,
                "title": title or None,
            }
            try:
                configure(payload, requested, source_copy)
            except ScheduleError as error:
                return None, error.user_message
            return payload, None

        def create_service_from_payload(base_payload):
            if source_copy:
                return create_service_from_copy(
                    db, g.user["id"], source_copy, base_payload, fields
                )

            payload = blank_service_payload(g.user["id"], rite)
            payload.update(base_payload)
            return create_service(db, payload)

        if add_mode == "multiple":
            raw_count = normalize_value(request.form.get("multi_count"))
            try:
                count = int(raw_count)
            except (TypeError, ValueError):
                count = 0
            if count < 2 or count > 10:
                return render_error("Select how many services to add (2-10).", 400)
            raw_dates = request.form.getlist("service_dates")
            if len(raw_dates) != count:
                return render_error("Provide a service date for each service.", 400)
            raw_handles = request.form.getlist("observance_handles")
            payloads = []
            for index, raw_date in enumerate(raw_dates):
                normalized_date = normalize_value(raw_date)
                handle = (
                    normalize_value(raw_handles[index])
                    if index < len(raw_handles)
                    else None
                )
                base_payload, error = build_base_payload(normalized_date, handle)
                if error:
                    message = (
                        "Service dates are required for each service."
                        if error == "Service date is required."
                        else error
                    )
                    return render_error(message, 400)
                payloads.append(base_payload)
            for payload in payloads:
                create_service_from_payload(payload)
            return redirect(url_for("main.services"))

        raw_date = normalize_value(request.form.get("service_date"))
        base_payload, error = build_base_payload(
            raw_date, normalize_value(request.form.get("observance_handle"))
        )
        if error:
            return render_error(error, 400)
        new_service_id = create_service_from_payload(base_payload)
        return redirect(url_for("main.service", service_id=new_service_id))

    @bp.route("/services", methods=["POST"])
    @login_required
    def services_create():
        return _create_service_from_request()

    bp.add_app_template_global(lambda: pastoral.TITLES, "pastoral_services")
    bp.add_app_template_global(lambda rite: rite in OFFICES, "is_office")

    @bp.route("/services/new", methods=["GET", "POST"])
    @login_required
    def services_new():
        return _create_service_from_request()

    @bp.route("/service/<int:service_id>")
    @login_required
    def service(service_id, rite=DEFAULT_RITE):
        db = get_database_gateway()
        existing_owner = db.fetch_one(
            "select user_id, revision from services where id=? limit 1", (service_id,)
        )
        if not existing_owner or existing_owner["user_id"] != plan_owner(service_id):
            return render_error("Service not found.", 404)
        context = build_plan_context(
            service_id, rite, plan_owner(service_id), OFFERTORY_DEFAULT_PREFIX
        )
        today = date.today().isoformat()
        copy_target_rows = db.fetch_all(
            """
            select id, title, season, service_date, rite, planning_metadata, observance_handle
            from services
            where user_id=?
              and id<>?
              and service_date is not null
              and service_date >= ?
              and coalesce(rite, ?) = ?
            order by service_date asc
            """,
            (
                plan_owner(service_id),
                service_id,
                today,
                DEFAULT_RITE,
                context["service"]["rite"] or DEFAULT_RITE,
            ),
        )
        pco_enabled = not g.get("plan_team") and user_has_feature(
            g.user, FEATURE_PCO_SYNC
        )
        pco_connection = None
        pco_service_types = []
        pco_link = get_service_pco_link(service_id, db=db)
        if pco_enabled:
            try:
                pco_connection = get_valid_pco_connection(plan_owner(service_id), db)
            except Exception:
                pco_connection = None
            if pco_connection:
                try:
                    pco_service_types = list_service_types(
                        current_app.config.get("PCO_API_BASE"),
                        pco_connection["access_token"],
                    )
                except Exception:
                    pco_service_types = []
        pco_sync_state = None
        pco_sync_at = None
        if pco_link:
            pco_sync_at = pco_link["last_synced_at"]
            service_updated_at = context.get("service", {}).get("updated_at")
            pco_sync_state = resolve_pco_sync_state(
                service_updated_at,
                pco_link["last_synced_at"],
                pco_link["last_sync_status"],
            )
        user_settings = resolve_user_settings(g.user)
        context.update(
            {
                "pco_connected": bool(pco_connection) if pco_enabled else False,
                "pco_link": pco_link,
                "pco_service_types": pco_service_types,
                "pco_sync_state": pco_sync_state,
                "pco_sync_at": pco_sync_at,
                "default_service_time": user_settings["default_service_time"],
                **history_context(db, plan_owner(service_id), service_id),
                "revision": existing_owner["revision"],
                "copy_target_services": format_services(copy_target_rows),
            }
        )
        return render_template("service.html", **context)

    @bp.get("/service/<int:service_id>/edit-liturgy")
    @login_required
    def edit_liturgy(service_id):
        db = get_database_gateway()
        owner = plan_owner(service_id)
        current = db.fetch_one(
            "select revision from services where id=? and user_id=?",
            (service_id, owner),
        )
        if not current:
            return render_error("Service not found.", 404)
        revision = current["revision"]
        expected = request.headers.get("X-Liturgy-Revision")
        if expected is not None and expected != str(revision):
            return render_error("Reload this service before editing.", 409)
        saved, data = load_service_for_text(service_id, owner)
        liturgy = build_rendered_ordinaries(
            service_id,
            saved,
            data,
            user_id=owner,
            include_metadata=True,
            reading_destination="owner",
        )
        if not liturgy:
            return render_error("Service not found.", 404)
        if expected is not None:
            return (
                render_template("_liturgy.html", editing=True, **liturgy),
                200,
                {
                    "X-Liturgy-Revision": str(revision),
                    "Cache-Control": "private, no-store",
                },
            )
        context = build_plan_context(
            service_id, DEFAULT_RITE, owner, OFFERTORY_DEFAULT_PREFIX
        )
        return (
            render_template(
                "service.html",
                liturgy=liturgy,
                revision=revision,
                **history_context(db, owner, service_id),
                **context,
            ),
            200,
            {"Cache-Control": "private, no-store"},
        )

    @bp.route("/service/<int:service_id>/copy-elements", methods=["POST"])
    @login_required
    def service_copy_elements(service_id):
        return review_copy(service_id=service_id)

    @bp.post("/services/apply-template")
    @login_required
    def apply_service_template():
        return review_copy(template_id=request.form.get("template_id", ""))

    def review_copy(service_id=None, template_id=None):
        raw_ids = request.form.getlist("service_ids")
        target_ids = []
        for raw_id in raw_ids:
            try:
                target_id = int(raw_id)
            except (TypeError, ValueError):
                continue
            if target_id not in target_ids:
                target_ids.append(target_id)

        if not target_ids:
            return render_error("Select at least one service to copy to.", 400)
        if service_id in target_ids:
            return render_error("Cannot copy a service to itself.", 400)

        db = get_database_gateway()
        if template_id is not None:
            template = next(
                (
                    item
                    for item in template_choices(db, g.user["id"])
                    if item["id"] == template_id
                ),
                None,
            )
            if not template:
                return render_error("Template not found.", 404)
            source_copy = json.loads(template["configuration"])
            source_name = template["name"]
            fields = list(REUSABLE)
        else:
            source_copy = load_service_copy_source(db, service_id, g.user["id"])
            if not source_copy:
                return render_error("Service not found.", 404)
            source = format_services([source_copy["service"]], long_date=True)[0]
            source_name = source["title"]
            if source["display_date"]:
                source_name += " · " + source["display_date"]
            fields = request.form.getlist("fields") or (
                [] if request.form.get("selective") else list(REUSABLE)
            )
            if not fields or not set(fields).issubset(COPY_FIELDS):
                return render_error("Select what to copy.", 400)

        placeholders = ",".join(["?"] * len(target_ids))
        target_rows = db.fetch_all(
            f"""
            select id, rite, service_date
            from services
            where user_id=? and id in ({placeholders})
            """,
            [g.user["id"], *target_ids],
        )
        if len(target_rows) != len(target_ids):
            return render_error("Service not found.", 404)

        today = date.today().isoformat()
        source_rite = service_copy_rite(source_copy)
        for row in target_rows:
            target_rite = row["rite"] or DEFAULT_RITE
            if target_rite != source_rite:
                return render_error("Service rite does not match.", 400)
            if not row["service_date"] or row["service_date"] < today:
                return render_error("Select future services only.", 400)

        targets = []
        for target_id in target_ids:
            payload = load_service_payload(db, target_id, g.user["id"])
            if not payload:
                return render_error("Service not found.", 404)
            if {"service_option_values", "order", "enabled"}.intersection(
                fields
            ) and special_key(source_copy) != special_key(payload):
                return render_error(
                    "Copy liturgical options only between services of the same liturgy.",
                    400,
                )
            if "service_option_values" in fields:
                try:
                    pastoral.check_day(
                        source_copy["service_option_values"], payload["service_date"]
                    )
                except ScheduleError as exc:
                    return render_error(exc.user_message, 400)
            custom = (
                db.fetch_all(
                    "select id,title,text from service_custom_elements where service_id=? order by id",
                    (target_id,),
                )
                if "custom" in fields
                else []
            )
            targets.append(
                dict(
                    id=target_id,
                    payload=payload,
                    display=format_services(
                        [dict(payload, id=target_id)], long_date=True
                    )[0],
                    custom=[dict(c) for c in custom],
                )
            )
        snapshot = json.dumps(
            [template_id, source_copy, fields, targets], sort_keys=True
        )
        revision = hashlib.sha256(snapshot.encode()).hexdigest()
        confirmed = request.form.get("revision")
        if confirmed != revision:
            return render_template(
                "copy_review.html",
                service_id=service_id,
                template_id=template_id,
                source_name=source_name,
                targets=targets,
                fields=fields,
                revision=revision,
                changed=bool(confirmed),
                source=source_copy,
            )
        # Allocate IDs before the first write so preparation failures cannot
        # strand a partially applied selection. Never split one destination.
        batches = []
        statements = []
        batch = []
        owner = g.user["id"]
        # The undo checkpoint doubles as a receipt when a bridge response is
        # lost. A revision bump alone could equally be another planner's edit.
        label = (
            ("Before template" if template_id else "Before copy")
            + " "
            + uuid.uuid4().hex
        )
        for target in targets:
            changes = checkpoint(
                owner, target["id"], target["payload"]["revision"], label
            ) + configuration_statements(
                db, owner, source_copy, target["id"], target["payload"], fields
            )
            if len(changes) > 50:
                return render_error("Too many custom elements to copy at once.", 400)
            if len(statements) + len(changes) > 50:
                batches.append((batch, statements))
                batch, statements = [], []
            batch.append(target)
            statements.extend(changes)
        batches.append((batch, statements))

        completed = []
        for batch, statements in batches:
            try:
                db.batch(statements)
            except Exception:
                current_app.logger.warning("Service copy interrupted", exc_info=True)
                try:
                    ids = [t["id"] for t in batch]
                    slots = ",".join("?" for _ in ids)
                    receipt = db.fetch_one(
                        f"select 1 from service_history where user_id=? and kind='undo' and label=? and service_id in ({slots}) limit 1",
                        (owner, label, *ids),
                    )
                    if receipt:
                        # D1 and SQLite commit every statement in a batch together.
                        completed.extend(batch)
                        continue
                    current = db.fetch_all(
                        f"select id,revision,rite,service_date from services where user_id=? and id in ({slots})",
                        (owner, *ids),
                    )
                except Exception:
                    current_app.logger.warning(
                        "Could not verify service copy", exc_info=True
                    )
                    current = None
                return render_copy_interruption(
                    completed,
                    batch,
                    targets,
                    current,
                    fields,
                    service_id,
                    template_id,
                    source_name,
                )
            completed.extend(batch)
        if template_id:
            count = len(targets)
            flash(
                f"Applied {source_name} to {count} service{'s' if count != 1 else ''}.",
                "success",
            )
            return redirect(url_for("main.services"))
        return redirect(url_for("main.service", service_id=service_id))

    @bp.route("/service/<int:service_id>/delete", methods=["POST"])
    @login_required
    def service_delete(service_id):
        archive_services(get_database_gateway(), g.user["id"], [service_id])
        return redirect(url_for("main.services"))

    @bp.route("/services/bulk-delete", methods=["POST"])
    @login_required
    def services_bulk_delete():
        raw_ids = request.form.getlist("service_ids")
        service_ids = []
        for raw_id in raw_ids:
            try:
                service_ids.append(int(raw_id))
            except (TypeError, ValueError):
                continue
        if not service_ids:
            return redirect(url_for("main.services"))

        archive_services(get_database_gateway(), g.user["id"], service_ids)
        return redirect(url_for("main.services"))
