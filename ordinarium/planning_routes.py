import hashlib
import json
import uuid
from datetime import date
from functools import lru_cache
from zoneinfo import available_timezones

from flask import (
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    url_for,
    jsonify,
)
from itsdangerous import URLSafeTimedSerializer, BadSignature
from requests import RequestException

from .plan_access import plan_owner
from .auth_session import login_required
from .db import get_database_gateway
from .error_pages import render_error
from .feature_flags import FEATURE_PCO_SYNC, user_has_feature
from .infrastructure import DatabaseStatement as SQL
from .pco_auth import get_valid_pco_connection
from .pco_client import PcoApiError, PcoAuthError
from .pco_sync import list_plan_templates, list_service_types
from .planning_defaults import (
    ACTIVE_OWNER,
    active_parish,
    check_zone,
    parish_snapshot,
    personal_settings,
    template_settings,
)
from .planning_time import read_metadata, validate_schedule
from .service_history import checkpoint, run_guarded, ServiceConflict
from .service_store import load_service_payload


def settings_context(db, owner):
    parish = active_parish(db, owner)
    people = []
    if parish and parish["owner_id"] == owner:
        people = db.fetch_all(
            """select u.id,u.email,m.status from parish_memberships m
        join users u on u.id=m.user_id where m.parish_id=? and u.id<>? and u.deleted_at is null
        order by u.email""",
            (parish["id"], owner),
        )
    groups = db.fetch_all(
        """select p.id,p.name,p.owner_id,m.status,u.email from parishes p
        join parish_memberships m on m.parish_id=p.id
        join users u on u.id=p.owner_id and u.deleted_at is null
        where m.user_id=? order by p.name""",
        (owner,),
    )
    return dict(
        parish=parish,
        people=people,
        groups=groups,
        preferences=personal_settings(db, owner),
    )


def save_personal_settings(db, owner, zone, inherit):
    db.execute(
        """insert into planning_library(user_id,kind,key,data) values (?,'preferences','service',?)
        on conflict(user_id,kind,key) do update set data=excluded.data""",
        (owner, json.dumps(dict(zone=zone, inherit_time=inherit))),
    )


def _pco_choices(db, owner, type_id):
    if not user_has_feature(g.user, FEATURE_PCO_SYNC):
        return [], []
    conn = get_valid_pco_connection(owner, db)
    if not conn:
        return [], []
    args = (current_app.config["PCO_API_BASE"], conn["access_token"])
    types = list_service_types(*args)
    plans = []
    if type_id and any(str(row["id"]) == type_id for row in types):
        plans = list_plan_templates(*args, type_id)
    return types, plans


_COMMON_ZONES = {
    "America/New_York": "New York (Eastern)",
    "America/Chicago": "Chicago (Central)",
    "America/Denver": "Denver (Mountain)",
    "America/Phoenix": "Phoenix (Arizona)",
    "America/Los_Angeles": "Los Angeles (Pacific)",
    "America/Anchorage": "Anchorage (Alaska)",
    "Pacific/Honolulu": "Honolulu (Hawaii)",
    "America/Toronto": "Toronto (Eastern)",
    "America/Vancouver": "Vancouver (Pacific)",
    "UTC": "Universal time (UTC)",
}


def planning_zone_name(zone):
    if zone in _COMMON_ZONES:
        return _COMMON_ZONES[zone]
    parts = zone.replace("_", " ").split("/")
    return parts[-1] + (
        " (" + ", ".join(reversed(parts[:-1])) + ")" if len(parts) > 1 else ""
    )


@lru_cache(maxsize=1)
def planning_zone_groups():
    available = available_timezones()
    common = [(key, label) for key, label in _COMMON_ZONES.items() if key in available]
    other = sorted(
        ((key, planning_zone_name(key)) for key in available - _COMMON_ZONES.keys()),
        key=lambda pair: pair[1],
    )
    return [("Common time zones", common), ("Other cities and regions", other)]


def register_planning_routes(bp):
    bp.add_app_template_global(planning_zone_name)
    bp.add_app_template_global(planning_zone_groups)

    @bp.post("/settings/parish")
    @login_required
    def parish_settings():
        db = get_database_gateway()
        owner = g.user["id"]
        action = request.form.get("action")
        pid = request.form.get("parish_id")
        if action in ("create", "edit"):
            name = request.form.get("name", "").strip()
            try:
                zone = check_zone(request.form.get("zone", "").strip())
            except ValueError as exc:
                return render_error(str(exc), 400)
            if not zone or not name or len(name) > 100:
                return render_error("Enter a parish name and time zone.", 400)
        deactivate = SQL(
            "update parish_memberships set status='inactive' where user_id=? and status='active'",
            (owner,),
        )
        if action == "create":
            pid = uuid.uuid4().hex
            db.batch(
                [
                    deactivate,
                    SQL(
                        "insert into parishes(id,owner_id,name,zone) values (?,?,?,?)",
                        (pid, owner, name, zone),
                    ),
                    SQL(
                        "insert into parish_memberships values (?,?,'active')",
                        (pid, owner),
                    ),
                ]
            )
        else:
            membership = db.fetch_one(
                """select p.owner_id,m.status from parishes p join parish_memberships m on p.id=m.parish_id
              join users u on u.id=p.owner_id and u.deleted_at is null
              where p.id=? and m.user_id=?""",
                (pid, owner),
            )
            if not membership:
                return render_error("Parish not found.", 404)
            if action in ("accept", "activate"):
                if (action == "accept") != (membership["status"] == "invited"):
                    return render_error("Check your current membership.", 409)
                db.batch(
                    [
                        deactivate,
                        SQL(
                            "update parish_memberships set status='active' where parish_id=? and user_id=?",
                            (pid, owner),
                        ),
                    ]
                )
            elif action == "leave" and membership["owner_id"] != owner:
                db.execute(
                    """delete from parish_memberships where parish_id=? and user_id=?
                        and not exists(select 1 from parishes where id=? and owner_id=?)""",
                    (pid, owner, pid, owner),
                )
            elif action == "pause" and membership["status"] == "active":
                db.batch([deactivate])
            elif membership["owner_id"] != owner or membership["status"] != "active":
                return render_error("Parish not found.", 404)
            elif action == "invite":
                changed = db.execute(
                    """insert or ignore into parish_memberships(parish_id,user_id,status)
                  select ?,id,'invited' from users where lower(email)=lower(?) and deleted_at is null and """
                    + ACTIVE_OWNER,
                    (pid, request.form.get("email", "").strip(), pid, owner),
                )
                if not changed.changes and not db.fetch_one(
                    "select 1 where " + ACTIVE_OWNER, (pid, owner)
                ):
                    return render_error("Parish not found.", 404)
                flash(
                    "Existing accounts can accept invitations in Service defaults. No email was sent.",
                    "success",
                )
            elif action == "remove":
                changed = db.execute(
                    "delete from parish_memberships where parish_id=? and user_id=? and user_id<>? and "
                    + ACTIVE_OWNER,
                    (pid, request.form.get("member_id", type=int), owner, pid, owner),
                )
                if not changed.changes:
                    return render_error("Member not found.", 404)
            elif action == "edit":
                db.execute(
                    "update parishes set name=?,zone=? where id=? and owner_id=?",
                    (name, zone, pid, owner),
                )
            elif action == "withdraw":
                changed = db.execute(
                    "delete from parish_templates where parish_id=? and id=? and "
                    + ACTIVE_OWNER,
                    (pid, request.form.get("template_id"), pid, owner),
                )
                if not changed.changes:
                    return render_error("Template not found.", 404)
            else:
                return render_error("Unknown parish action.", 400)
        return redirect(url_for("main.settings", _anchor="parish"))

    @bp.route("/services/templates/<template_id>/publish", methods=["GET", "POST"])
    @login_required
    def publish_template(template_id):
        db = get_database_gateway()
        owner = g.user["id"]
        parish = active_parish(db, owner)
        item = db.fetch_one(
            "select * from service_templates where user_id=? and id=?",
            (owner, template_id),
        )
        if not parish or parish["owner_id"] != owner or not item:
            return render_error("Template not found.", 404)
        from .special_dates import special_key

        config = parish_snapshot(json.loads(item["configuration"]), template_id)
        if special_key(config):
            return render_error(
                "Use the parish library for a special liturgy. Parish defaults apply to every date.",
                400,
            )
        old = db.fetch_one(
            "select id,name from parish_templates where parish_id=? and rite=?",
            (parish["id"], item["rite"]),
        )
        signer = URLSafeTimedSerializer(current_app.secret_key, salt="parish-template")
        digest = hashlib.sha256(
            json.dumps(
                [
                    owner,
                    dict(parish),
                    item["id"],
                    item["name"],
                    config,
                    dict(old) if old else None,
                ],
                sort_keys=True,
            ).encode()
        ).hexdigest()
        if request.method == "POST":
            try:
                current = signer.loads(request.form.get("review", ""), max_age=900)
            except BadSignature:
                current = None
            if current != digest:
                return render_error(
                    "The review expired or changed. Review the template again.", 409
                )
            changed = db.execute(
                """insert into parish_templates(id,parish_id,rite,name,configuration)
                select ?,?,?,?,? where """
                + ACTIVE_OWNER
                + """
               on conflict(parish_id,rite) do update set id=excluded.id,name=excluded.name,configuration=excluded.configuration""",
                (
                    uuid.uuid4().hex,
                    parish["id"],
                    item["rite"],
                    item["name"],
                    json.dumps(config),
                    parish["id"],
                    owner,
                ),
            )
            if not changed.changes:
                return render_error("Template not found.", 404)
            flash("Parish default published.", "success")
            return redirect(url_for("main.services", _anchor="templates"))
        return render_template(
            "publish_template.html",
            item=item,
            old=old,
            parish=parish,
            config=config,
            review=signer.dumps(digest),
        )

    @bp.route("/services/templates/<template_id>/preferences", methods=["GET", "POST"])
    @login_required
    def template_preferences(template_id):
        db = get_database_gateway()
        owner = g.user["id"]
        item = db.fetch_one(
            "select * from service_templates where user_id=? and id=?",
            (owner, template_id),
        )
        if not item:
            return render_error("Template not found.", 404)
        config = json.loads(item["configuration"])
        prefs = config.get("settings", {})
        type_id = request.values.get(
            "pco_service_type_id", prefs.get("pco_service_type_id")
        )
        try:
            types, plans = _pco_choices(db, owner, type_id)
        except (PcoApiError, PcoAuthError, RequestException):
            types, plans = [], []
            flash(
                "Planning Center choices are unavailable. Saved suggestions will be kept.",
                "error",
            )
        if request.args.get("options"):
            return jsonify(
                [dict(id=str(t["id"]), name=t["attributes"].get("name")) for t in plans]
            )
        if request.method == "POST":
            try:
                settings = template_settings(request.form)
            except ValueError as exc:
                return render_error(str(exc), 400)
            for field, rows in (
                ("pco_service_type_id", types),
                ("pco_plan_template_id", plans),
            ):
                if field in settings and not any(
                    settings[field] == str(r["id"]) for r in rows
                ):
                    return render_error(
                        "Check the Planning Center choices for this connection.", 400
                    )
                if not types and prefs.get(field):
                    settings[field] = prefs[field]
            config["settings"] = settings
            db.execute(
                "update service_templates set configuration=? where id=? and user_id=?",
                (json.dumps(config), template_id, owner),
            )
            flash(
                "Template preferences saved. Previously created services are unchanged.",
                "success",
            )
            return redirect(url_for("main.services", _anchor="templates"))
        return render_template(
            "planning_preferences.html",
            item=item,
            values=prefs,
            types=types,
            plans=plans,
        )

    @bp.route("/service/<int:service_id>/schedule", methods=["GET", "POST"])
    @login_required
    def service_schedule(service_id):
        db = get_database_gateway()
        owner = plan_owner(service_id)
        service = load_service_payload(db, service_id, owner)
        if not service:
            return render_error("Service not found.", 404)
        values = read_metadata(service.get("planning_metadata"))
        error = None
        if request.method == "POST":
            revision = request.form.get("revision", type=int)
            if revision != service["revision"]:
                return render_error(
                    "This service changed. Reload it before editing the schedule.", 409
                )
            for key in ("time", "zone", "fold", "location", "export_format"):
                if key in request.form:
                    values[key] = request.form[key].strip()
            try:
                validate_schedule(service["service_date"], values)
                from .triduum import validate_time

                validate_time(
                    service["service_option_values"].get("special.rite"),
                    values,
                    service["service_date"],
                )
                if values.get("export_format", "pdf") not in ("pdf", "docx"):
                    raise ValueError("Choose PDF or Word.")
            except ValueError as exc:
                error = str(exc)
            else:
                updates = checkpoint(
                    owner, service_id, revision, "Before schedule change"
                )
                updates.append(
                    SQL(
                        """update services set planning_metadata=?, revision=revision+1,updated_at=CURRENT_TIMESTAMP
                where id=? and user_id=? and revision=?""",
                        (json.dumps(values), service_id, owner, revision),
                    )
                )
                try:
                    run_guarded(db, updates, {service_id: revision}, owner)
                except ServiceConflict:
                    return render_error(
                        "This service changed. Reload it before editing the schedule.",
                        409,
                    )
                return redirect(url_for("main.service", service_id=service_id))
        return render_template(
            "planning_preferences.html",
            service=service,
            service_day=(
                date.fromisoformat(service["service_date"]).strftime("%A, %B %-d, %Y")
                if service["service_date"]
                else "Undated"
            ),
            service_id=service_id,
            values=values,
            error=error,
        ), (400 if error else 200)
