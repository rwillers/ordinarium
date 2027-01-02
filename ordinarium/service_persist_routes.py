import json
from datetime import date

from flask import flash, g, jsonify, redirect, render_template, request, url_for

from .placements import EXHORTATION, placement_options, valid_placement_order
from .plan_tokens import parse_plan_tokens
from .plan_access import plan_owner
from .auth_session import login_required
from .db import get_database_gateway
from .error_pages import render_error
from .infrastructure import DatabaseStatement
from .planning_time import ScheduleError, read_metadata, validate_schedule
from .liturgical_calendar import resolve_observance, resolve_season
from .offices import OFFICES, office_title
from .special_dates import configure, special_key
from .service_history import ServiceConflict
from .service_defaults import DEFAULT_RITE, OFFERTORY_DEFAULT_PREFIX
from .service_planning import (
    build_plan_context,
    normalize_plan_token,
    _resolve_lesson_references,
)
from .service_store import load_service_payload, update_service_columns


def _date_change(service_id, saved, new_date, fold):
    try:
        day = date.fromisoformat(new_date)
    except ValueError:
        raise ScheduleError("Choose a valid service date.") from None
    if day.isoformat() != new_date or not 2 <= day.year <= 9998:
        raise ScheduleError("Choose a valid service date.")

    # A repeated hour choice applies to one date only.
    schedule = read_metadata(saved["planning_metadata"])
    previous_fold = schedule.pop("fold", None)
    if fold is not None:
        schedule["fold"] = fold
    from .triduum import validate_time

    validate_time(special_key(saved), schedule, day)
    validate_schedule(day, schedule, can_choose_fold=fold is not None)
    if previous_fold == schedule.get("fold"):
        return []
    # Change only the occurrence, in the date edit's undo checkpoint.
    return [
        DatabaseStatement(
            """update services set planning_metadata=json_patch(planning_metadata, json_object('fold', ?))
           where id=? and user_id=?""",
            (schedule.get("fold"), service_id, saved["user_id"]),
        )
    ]


def register_service_persist_routes(bp):
    @bp.route("/service/<int:service_id>", methods=["PATCH"])
    @login_required
    def service_update(service_id):
        def normalize_value(value):
            if value is None:
                return None
            value = value.strip()
            return value or None

        is_autosave = request.form.get(
            "autosave"
        ) == "1" or "application/json" in request.headers.get("Accept", "")

        raw_order = request.form.get("ids", "")
        order_tokens = []
        if raw_order:
            for value in raw_order.split(","):
                token = normalize_plan_token(value)
                if token:
                    order_tokens.append(token)
        order_json = json.dumps(order_tokens)

        raw_disabled = request.form.get("disabled", "")
        disabled_tokens = []
        if raw_disabled:
            for value in raw_disabled.split(","):
                token = normalize_plan_token(value)
                if token:
                    disabled_tokens.append(token)
        disabled_json = json.dumps(disabled_tokens)

        db = get_database_gateway()
        existing_data = load_service_payload(db, service_id, plan_owner(service_id))
        if not existing_data:
            if is_autosave:
                return jsonify({"ok": False, "error": "Service not found."}), 404
            return render_error("Service not found.", 404)
        if existing_data.get("rite") in OFFICES and "ids" in request.form:
            from .office_plan import retain_positions

            retain_positions(
                existing_data["rite"],
                order_tokens,
                disabled_tokens,
                parse_plan_tokens(existing_data["text_order"]),
                parse_plan_tokens(existing_data["text_disabled"]),
            )
            order_json = json.dumps(order_tokens)
            disabled_json = json.dumps(disabled_tokens)
        lesson_overrides = existing_data.get("lesson_overrides") or {}
        proper_overrides = existing_data.get("proper_overrides") or {}
        payload = {
            "user_id": plan_owner(service_id),
            "revision": existing_data["revision"],
            "title": existing_data.get("title"),
            "rite": existing_data.get("rite", DEFAULT_RITE),
            "season": None,
            "service_date": existing_data.get("service_date"),
            "observance_handle": existing_data.get("observance_handle"),
            "lesson_overrides": lesson_overrides,
            "offertory_sentence_id": existing_data.get("offertory_sentence_id"),
            "proper_overrides": proper_overrides,
            "service_option_values": existing_data.get("service_option_values") or {},
        }
        payload.update(
            {
                "rite": normalize_value(request.form.get("rite")) or payload["rite"],
                "service_date": normalize_value(request.form.get("service_date"))
                or payload["service_date"],
                "text_order": (
                    order_json if "ids" in request.form else existing_data["text_order"]
                ),
                "text_disabled": (
                    disabled_json
                    if "disabled" in request.form
                    else existing_data["text_disabled"]
                ),
                "observance_handle": normalize_value(
                    request.form.get("observance_handle")
                ),
            }
        )
        if payload["rite"] != existing_data["rite"] and (
            payload["rite"] in OFFICES or existing_data["rite"] in OFFICES
        ):
            message = "Start a new service to change to or from a Daily Office."
            if is_autosave:
                return jsonify(ok=False, error=message), 400
            return render_error(message, 400)
        if "ids" in request.form and (EXHORTATION in order_tokens) != (
            EXHORTATION in parse_plan_tokens(existing_data["text_order"])
        ):
            raise ServiceConflict
        order_changed = "ids" in request.form or "disabled" in request.form
        if (
            order_changed or payload["rite"] != existing_data["rite"]
        ) and not valid_placement_order(
            payload["rite"],
            parse_plan_tokens(payload["text_order"]),
            parse_plan_tokens(payload["text_disabled"]),
        ):
            message = "The service order contains a repeated or unavailable section. Refresh the plan before saving."
            if is_autosave:
                return jsonify(ok=False, error=message), 400
            return render_error(message, 400)
        if "ids" in request.form:
            payload["service_option_values"] = placement_options(
                parse_plan_tokens(payload["text_order"]),
                payload["service_option_values"],
            )
        extra = []
        if (
            payload["service_date"]
            and payload["service_date"] != existing_data["service_date"]
        ):
            supplied = request.headers.get("X-Service-Revision")
            if supplied is not None and supplied != str(existing_data["revision"]):
                raise ServiceConflict
            try:
                extra = _date_change(
                    service_id,
                    existing_data,
                    payload["service_date"],
                    request.form.get("fold"),
                )
            except ValueError as exc:
                reason = (
                    exc.user_message
                    if isinstance(exc, ScheduleError)
                    else "Check the service schedule and try again."
                )
                message = f"{reason} The date hasn’t changed."
                if is_autosave:
                    return (
                        jsonify(
                            ok=False,
                            error=message,
                            saved_date=existing_data["service_date"],
                            saved_observance=existing_data["observance_handle"],
                        ),
                        400,
                    )
                return render_error(message, 400)
        observance = None
        if payload["service_date"]:
            try:
                observance = resolve_observance(
                    date.fromisoformat(payload["service_date"]),
                    payload["observance_handle"],
                )
            except ValueError:
                observance = None
            if observance:
                payload["observance_handle"] = observance.handle
        if observance:
            payload["title"] = observance.name or observance.alternative_name or ""
        if payload["rite"] in OFFICES:
            payload["title"] = office_title(payload["rite"], observance)
        if (
            special_key(payload)
            or payload["observance_handle"] != existing_data["observance_handle"]
            or payload["service_date"] != existing_data["service_date"]
            or payload["rite"] != existing_data["rite"]
        ):
            try:
                configure(payload)
                from . import pastoral

                if special_key(payload) in pastoral.TITLES:
                    payload["title"] = pastoral.display_title(
                        payload["service_option_values"], existing_data.get("title")
                    )
            except ScheduleError as error:
                if is_autosave:
                    return (
                        jsonify(
                            ok=False,
                            error=error.user_message,
                            saved_date=existing_data["service_date"],
                            saved_observance=existing_data["observance_handle"],
                        ),
                        400,
                    )
                return render_error(error.user_message, 400)
        office_defaults = {}
        if payload["rite"] in OFFICES and payload.get("service_date"):
            from .offices import readings

            try:
                office_defaults = readings(
                    payload["rite"],
                    date.fromisoformat(payload["service_date"]),
                    payload["service_option_values"],
                    payload["observance_handle"],
                )
            except ValueError:
                return (
                    jsonify(
                        ok=False,
                        error="Check the date and the readings in Office settings.",
                    ),
                    400,
                )
        if not payload["service_date"]:
            if is_autosave:
                return (
                    jsonify(
                        {
                            "ok": False,
                            "error": "Service date is required before changes can be saved.",
                        }
                    ),
                    400,
                )
            context = build_plan_context(
                service_id,
                payload["rite"],
                plan_owner(service_id),
                OFFERTORY_DEFAULT_PREFIX,
            )
            context["service"]["service_date"] = payload["service_date"] or ""
            flash("Service date is required.", "error")
            return render_template("service.html", **context), 400
        if payload["service_date"]:
            try:
                payload["season"] = resolve_season(
                    date.fromisoformat(payload["service_date"])
                )
            except ValueError:
                payload["season"] = None
        else:
            payload["season"] = None

        if special_key(payload) == "vigil":
            payload["season"] = "Easter"
        update_service_columns(db, service_id, payload, extra)
        if is_autosave:
            return jsonify(
                {
                    "ok": True,
                    "can_share": bool(payload.get("service_date")),
                    "service_title": payload.get("title") or "",
                    "service_date": payload.get("service_date") or "",
                    "service_season": payload.get("season") or "",
                    "observance_handle": payload.get("observance_handle"),
                    "lesson_defaults": (
                        office_defaults
                        if payload["rite"] in OFFICES
                        else _resolve_lesson_references(
                            payload.get("service_date"),
                            payload.get("observance_handle"),
                        )
                    ),
                }
            )
        action = request.form.get("action", "")
        if action == "generate":
            return redirect(url_for("main.service_view", service_id=service_id))
        return redirect(url_for("main.service", service_id=service_id))
