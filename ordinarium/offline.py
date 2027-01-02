"""Only a dedicated, rights-filtered version can be downloaded for worship."""

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from flask import abort, current_app, g, jsonify, render_template, request

from .auth_session import login_required
from .service_formatting import full_date
from .reading_choices import reading_label


def removal_time(day, zone, device_zone, now):
    for name in (zone, device_zone, "UTC"):
        if not name:
            continue
        try:
            local = ZoneInfo(name)
            break
        except (ZoneInfoNotFoundError, ValueError):
            continue
    expires = now + timedelta(hours=48)
    if day:
        end = date.fromisoformat(str(day)) + timedelta(days=2)
        midnight = datetime.combine(end, time.min, local)
        if midnight > now:
            expires = midnight
    return expires.astimezone(timezone.utc), local.key


def download_messages(edition):
    # Reference-only readings are expected, and distinct from failed lookups.
    full = {
        source["key"] for source in edition["sources"] if source["display"] == "full"
    }
    keys = {
        "The Lessons (1)": "lesson_1",
        "The Lessons (2)": "lesson_2",
        "The Lessons (Psalter)": "psalm",
        "The Lessons (Gospel)": "gospel",
    }
    labels = []
    for row in edition["context"]["ordinaries"]:
        if row["type"] == "custom":
            continue
        key = keys.get(row.get("detailed_title"))
        if row["token"].startswith("reading:"):
            key = row["token"].split(":", 1)[1]
        if key and key not in full:
            labels.append(reading_label(key))
    messages = [i["message"] for i in edition["issues"] if i["kind"] != "info"]
    if labels:
        messages.append("References only · " + ", ".join(labels))
    return messages


def register_offline(bp):
    @bp.get("/offline-worker.js")
    def offline_worker():
        response = current_app.send_static_file("scripts/offline-worker.js")
        response.headers["Cache-Control"] = "no-cache"
        return response

    @bp.get("/saved")
    def saved_services():
        return current_app.send_static_file("saved.html")

    @bp.post("/service/<int:service_id>/offline")
    @login_required
    def offline_copy(service_id):
        from .editions import resolve_edition
        from .plan_access import plan_owner
        from .worship import prepare_reader

        owner = g.user["id"]
        edition = resolve_edition(
            service_id, plan_owner(service_id, read=True), destination="offline"
        )
        if not edition:
            abort(404)
        reviewed = request.form.get("stamp")
        if reviewed and reviewed != edition["stamp"]:
            return jsonify(changed=True), 409
        now = datetime.now(timezone.utc)
        expires, zone = removal_time(
            edition["day"], edition["zone"], request.form.get("zone"), now
        )
        context = edition["context"]
        version = prepare_reader(context)
        payload = dict(
            id=str(service_id),
            account=str(owner),
            revision=edition["revision"],
            version=version,
            stamp=edition["stamp"],
            title=context.get("service_title") or context["title"],
            rite=context["rite"],
            day=full_date(edition["day"]),
            saved=now.isoformat(),
            expires=expires.isoformat(),
            zone=zone,
            messages=download_messages(edition),
            blocked=edition["blocked"],
        )
        if reviewed and not edition["blocked"]:
            context["generated_at_display"] = now.strftime("%B %d, %Y at %H:%M UTC")
            payload["html"] = render_template(
                "_offline_copy.html",
                reader_key=f"{owner}:{service_id}",
                reader_version=version,
                **context,
            )
        response = jsonify(payload)
        response.headers["Cache-Control"] = "private, no-store"
        return response
