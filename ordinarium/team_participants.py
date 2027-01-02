"""Read-only, on-demand plan roster. No roster identities become access grants."""

from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from uuid import uuid4
from urllib.parse import urlsplit

import requests
from flask import (
    abort,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    url_for,
)

from .auth_session import login_required
from .db import get_database_gateway
from .feature_flags import parse_feature_flags, FEATURE_PCO_SYNC
from .infrastructure import DatabaseStatement as SQL
from .pco_auth import get_valid_pco_connection
from .pco_client import (
    api_request,
    DEFAULT_API_BASE,
    begin_pco_request_deadline,
    end_pco_request_deadline,
    PcoApiError,
    PcoAuthError,
)
from .service_review import digest
from .team_ministry import assignments, field, MINISTRIES
from .token_encryption import decrypt_token, TokenEncryptionError
from .team_services import team_service
from .workspace import access_for


def delegate(team):
    return get_database_gateway().fetch_one(
        "select * from parish_roster_delegates where parish_id=?", (team["id"],)
    )


def _members(db, team):
    return db.fetch_all(
        """select id,email from users where deleted_at is null and
    (id=? or id in (select user_id from workspace_members where parish_id=? and status='accepted')) order by email""",
        (team["owner_id"], team["id"]),
    )


def _plan(db, service_id):
    return db.fetch_one(
        "select * from ministry_plans where service_id=?", (service_id,)
    )


def _id(value):
    if (
        not isinstance(value, str)
        or not value.isascii()
        or not value.isdecimal()
        or len(value) > 20
    ):
        raise ValueError
    return value


class LookupUnavailable(Exception):
    pass


COORDINATOR = """exists(select 1 from parishes p
    join users o on o.id=p.owner_id and o.deleted_at is null
    join users u on u.id=? and u.deleted_at is null
    left join workspace_members m on m.parish_id=p.id and m.user_id=u.id and m.status='accepted'
    where p.id=? and (p.owner_id=u.id or (m.role='editor' and m.can_coordinate=1)))"""

CONNECTION = """exists(select 1 from parish_roster_delegates d
    join users u on u.id=d.user_id and u.deleted_at is null
    join pco_connections c on c.user_id=d.user_id
    join parishes p on p.id=d.parish_id
    left join workspace_members m on m.parish_id=d.parish_id and m.user_id=d.user_id and m.status='accepted'
    where d.grant_id=? and d.parish_id=? and d.user_id=? and d.organization_id is ?
    and c.version=? and c.access_token=? and u.feature_flags=? and c.scope=?
    and (p.owner_id=u.id or m.user_id is not null))"""

PLAN = """exists(select 1 from ministry_plans where service_id=? and grant_id=? and plan_id=? and service_type_id=?)"""


def _current_connection(db, user):
    return db.fetch_one(
        "select version,access_token,scope from pco_connections where user_id=?",
        (user,),
    )


def _reader(db, team, grant):
    user = grant["user_id"]
    if not access_for(db, team["id"], user):
        abort(404)
    flags = db.fetch_one("select feature_flags from users where id=?", (user,))
    if not parse_feature_flags(flags["feature_flags"]).get(FEATURE_PCO_SYNC):
        raise LookupUnavailable(
            "The designated member needs Planning Center access in Ordinarium."
        )
    connection = get_valid_pco_connection(user, db=db)
    if not connection or "services" not in (connection.get("scope") or "").split():
        raise LookupUnavailable(
            "Ask the designated member to reconnect Planning Center with Services access in Settings."
        )
    identity = _current_connection(db, user)
    if (
        not identity
        or identity["version"] != connection["version"]
        or identity["scope"] != connection["scope"]
        or decrypt_token(
            identity["access_token"], user_id=user, field_name="access_token"
        )
        != connection["access_token"]
    ):
        abort(409)
    binding = (
        grant["grant_id"],
        team["id"],
        user,
        grant["organization_id"],
        identity["version"],
        identity["access_token"],
        flags["feature_flags"],
        identity["scope"],
    )

    def authorized():
        if not db.fetch_one("select 1 ok where " + CONNECTION, binding):
            abort(409)

    base = current_app.config.get("PCO_API_BASE") or DEFAULT_API_BASE

    def read(path, many=False, params=None):
        target = "/services/v2" + path
        rows = []
        for _ in range(12):
            authorized()
            result = api_request(
                "GET", base, target, connection["access_token"], params=params
            )
            if not many:
                return result["data"]
            rows.extend(result["data"])
            link = (result.get("links") or {}).get("next")
            if not link:
                return rows
            # Never forward the bearer token to a URL supplied by a response.
            page = urlsplit(link)
            if page.path != "/services/v2" + path or not page.query:
                raise ValueError
            target = page.path + "?" + page.query
            params = None
        raise LookupUnavailable(
            "The list is too large to check here. Review the plan in Planning Center."
        )

    return read, authorized, binding


def _label(row):
    attrs = row["attributes"]
    return (
        " · ".join(
            dict.fromkeys(
                str(attrs[key]) for key in ("name", "dates", "title") if attrs.get(key)
            )
        )[:200]
        or "Plan " + row["id"]
    )


def _roster(rows):
    for row in rows:
        attrs = row["attributes"]
        name = attrs.get("name")
        status = str(attrs.get("status", "")).lower()
        state = {
            "c": "Confirmed",
            "confirmed": "Confirmed",
            "u": "Unconfirmed",
            "unconfirmed": "Unconfirmed",
            "d": "Declined",
            "declined": "Declined",
            "p": "Pending",
            "pending": "Pending",
        }.get(status, "Unavailable")
        yield dict(
            id=_id(row["id"]),
            name=name or "Vacant",
            position=attrs.get("team_position_name") or "Team member",
            status=state if name else "Vacant",
        )


def _lookup(db, team, service_id, grant, plan, action):
    consent = action == "consent"
    if consent and grant["user_id"] != g.user["id"]:
        abort(404)
    if not consent and (not team["can_coordinate"] or not grant["organization_id"]):
        abort(404)
    read, authorized, binding = _reader(db, team, grant)
    guard = COORDINATOR + " and " + CONNECTION
    params = (g.user["id"], team["id"], *binding)
    org = read("")
    org_id = _id(org["id"])

    def recheck():
        authorized()
        now, _ = team_service(service_id)
        if (
            now != team
            or grant != delegate(team)
            or plan != _plan(db, service_id)
            or not access_for(db, team["id"], grant["user_id"])
        ):
            abort(409)

    recheck()
    if consent:
        if grant["organization_id"]:
            abort(409)
        db.execute(
            "update parish_roster_delegates set organization_id=?, organization_name=? where grant_id=? and organization_id is null and "
            + CONNECTION,
            (org_id, org["attributes"]["name"][:180], grant["grant_id"], *binding),
        )
        return
    if org_id != grant["organization_id"]:
        raise LookupUnavailable(
            "The Planning Center organization changed. Stop sharing and request fresh permission."
        )
    if action == "types":
        rows = read("/service_types", True, {"per_page": 100})
        recheck()
        return {"types": [(_id(r["id"]), _label(r)) for r in rows]}
    type_id = _id(field("type_id", 20))
    path = f"/service_types/{type_id}/plans"
    if action == "plans":
        rows = read(path, True, {"filter": "future", "per_page": 100})
        recheck()
        return {
            "type_id": type_id,
            "options": [(_id(r["id"]), _label(r)) for r in rows],
        }
    plan_id = _id(field("plan_id", 20))
    path += "/" + plan_id
    verified = read(path)
    if (
        _id(verified["id"]) != plan_id
        or verified.get("relationships", {})
        .get("service_type", {})
        .get("data", {})
        .get("id", type_id)
        != type_id
    ):
        raise LookupUnavailable(
            "This plan no longer matches the selected service type. Choose again."
        )
    recheck()
    if action == "link":
        if plan:
            guard += " and " + PLAN
            params += (
                service_id,
                grant["grant_id"],
                plan["plan_id"],
                plan["service_type_id"],
            )
        else:
            guard += " and not exists(select 1 from ministry_plans where service_id=?)"
            params += (service_id,)
        results = db.batch(
            [
                SQL(
                    """insert into ministry_plans(service_id,grant_id,plan_id,service_type_id,plan_name)
            select ?,?,?,?,? where """
                    + guard
                    + """
            on conflict(service_id) do update set grant_id=excluded.grant_id,plan_id=excluded.plan_id,
            service_type_id=excluded.service_type_id,plan_name=excluded.plan_name,checked_at=null""",
                    (
                        service_id,
                        grant["grant_id"],
                        plan_id,
                        type_id,
                        _label(verified),
                        *params,
                    ),
                ),
                SQL(
                    "delete from ministry_roster_links where service_id=? and changes()=1",
                    (service_id,),
                ),
            ]
        )
        if not results[0].metadata.changes:
            abort(409)
        flash(
            "Plan linked. Previous roster matches were cleared. Local assignments are unchanged.",
            "success",
        )
        return
    if not plan or (plan["service_type_id"], plan["plan_id"]) != (type_id, plan_id):
        abort(409)
    roster = list(_roster(read(path + "/team_members", True, {"per_page": 100})))
    recheck()
    guard += " and " + PLAN
    params += (service_id, grant["grant_id"], plan_id, type_id)
    updates = []
    if action == "match":
        assignment = field("assignment", 32, False)
        remote = field("remote", 20)
        if remote not in {r["id"] for r in roster} or (
            assignment and assignment not in {a["id"] for a in assignments(service_id)}
        ):
            abort(404)
        if assignment:
            guard += " and exists(select 1 from ministry_assignments where id=? and service_id=?)"
            params += (assignment, service_id)
        updates.append(
            SQL(
                "delete from ministry_roster_links where service_id=? and team_member_id=? and "
                + guard,
                (service_id, remote, *params),
            )
        )
        if assignment:
            updates.append(
                SQL(
                    """insert into ministry_roster_links(assignment_id,service_id,team_member_id)
            select ?,?,? where """
                    + guard
                    + " on conflict(assignment_id) do update set team_member_id=excluded.team_member_id",
                    (assignment, service_id, remote, *params),
                )
            )
    updates.append(
        SQL(
            "update ministry_plans set checked_at=CURRENT_TIMESTAMP where service_id=? and "
            + guard,
            (service_id, *params),
        )
    )
    if not db.batch(updates)[-1].metadata.changes:
        abort(409)
    authorized()
    if not db.fetch_one("select 1 ok where " + guard, params):
        abort(409)
    matches = {
        r["team_member_id"]: r["assignment_id"]
        for r in db.fetch_all(
            "select * from ministry_roster_links where service_id=?", (service_id,)
        )
    }
    return {"roster": roster, "matches": matches, "local": assignments(service_id)}


def _checked(plan, team):
    if not plan or not plan["checked_at"]:
        return None
    dt = datetime.fromisoformat(plan["checked_at"]).replace(tzinfo=timezone.utc)
    try:
        dt = dt.astimezone(ZoneInfo(team["zone"] or "UTC"))
    except (ZoneInfoNotFoundError, ValueError):
        pass
    return dt.strftime("%A, %B %-d, %Y at %-I:%M %p %Z")


def _stamp(db, team, grant, plan):
    if not (
        grant
        and team["can_coordinate"]
        and access_for(db, team["id"], grant["user_id"])
    ):
        abort(404)
    identity = db.fetch_one(
        """select c.version,c.updated_at,u.feature_flags from users u left join pco_connections c on c.user_id=u.id where u.id=?""",
        (grant["user_id"],),
    )
    return digest([g.user["id"], team, grant, plan, identity])


def register_participants(bp):
    bp.add_app_template_global(delegate, "roster_delegate")

    @bp.route("/team/services/<int:service_id>/participants", methods=["GET", "POST"])
    @login_required
    def team_participants(service_id):
        db = get_database_gateway()
        team, service = team_service(service_id)
        grant = delegate(team)
        mine = bool(grant and grant["user_id"] == g.user["id"])
        owner = team["role"] == "owner"
        if not team["can_coordinate"] and not mine:
            abort(404)
        plan = _plan(db, service_id)
        if request.args.get("access"):
            return (
                "",
                204 if request.args["access"] == _stamp(db, team, grant, plan) else 409,
                {"Cache-Control": "private, no-store"},
            )
        extra = {}
        if request.method == "POST":
            action = field("action", 20)
            if action == "vacancy" and team["can_coordinate"]:
                ministry = field("ministry", 12)
                if ministry not in MINISTRIES:
                    abort(400)
                if not db.execute(
                    """insert into ministry_assignments(id,service_id,ministry,status,position,invited_by) select ?,?,?,'vacant',?,? where """
                    + COORDINATOR,
                    (
                        uuid4().hex,
                        service_id,
                        ministry,
                        field("position", 80),
                        g.user["id"],
                        g.user["id"],
                        team["id"],
                    ),
                ).changes:
                    abort(409)
                flash("Vacancy added to ministry assignments.", "success")
            elif action == "request" and owner:
                member = request.form.get("member", type=int)
                if grant or member not in {m["id"] for m in _members(db, team)}:
                    abort(409)
                if not db.execute(
                    """insert into parish_roster_delegates(parish_id,user_id,grant_id)
                    select p.id,u.id,? from parishes p join users u on u.id=? and u.deleted_at is null
                    left join workspace_members m on m.parish_id=p.id and m.user_id=u.id and m.status='accepted'
                    where p.id=? and p.owner_id=? and (p.owner_id=u.id or m.user_id is not null)
                    on conflict(parish_id) do nothing""",
                    (uuid4().hex, member, team["id"], g.user["id"]),
                ).changes:
                    abort(409)
            elif not grant or field("grant", 32) != grant["grant_id"]:
                abort(409)
            elif action == "revoke" and (owner or mine):
                db.execute(
                    "delete from parish_roster_delegates where grant_id=? and (user_id=? or parish_id in (select id from parishes where owner_id=?))",
                    (grant["grant_id"], g.user["id"], g.user["id"]),
                )
            elif action in ("consent", "types", "plans", "link", "check", "match"):
                deadline = begin_pco_request_deadline(18)
                try:
                    extra = _lookup(db, team, service_id, grant, plan, action)
                except LookupUnavailable as error:
                    flash("Roster unavailable. " + str(error), "error")
                except PcoApiError as error:
                    reason = {
                        429: "Planning Center is busy. Try again later.",
                        403: "Check the member’s permissions in Planning Center.",
                        401: "Ask the member to reconnect in Settings.",
                        404: "Check the linked plan.",
                    }.get(error.status_code, "Try again later.")
                    flash("Roster unavailable. " + reason, "error")
                except (
                    PcoAuthError,
                    TokenEncryptionError,
                    requests.RequestException,
                    ValueError,
                    AttributeError,
                    TypeError,
                    KeyError,
                ):
                    flash(
                        "Roster unavailable. Check the connection in Settings and try again.",
                        "error",
                    )
                finally:
                    end_pco_request_deadline(deadline)
            else:
                abort(404)
            if not extra:
                return redirect(
                    url_for("main.team_participants", service_id=service_id)
                )
        plan = _plan(db, service_id)
        return (
            render_template(
                "team_participants.html",
                service=service,
                team=team,
                grant=grant,
                mine=mine,
                owner=owner,
                members=_members(db, team) if owner else [],
                plan=plan,
                checked=_checked(plan, team),
                stamp=_stamp(db, team, grant, plan) if extra else None,
                **extra,
            ),
            200,
            {"Cache-Control": "private, no-store"},
        )
