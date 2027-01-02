"""Control access to each URL independently of the edition behind it."""

from datetime import datetime, timezone
from io import BytesIO
import uuid
from zoneinfo import ZoneInfo

from flask import (
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)

from .auth_session import login_required
from .db import get_database_gateway
from .infrastructure import DatabaseStatement as SQL
from .password_security import hash_password
from .planning_time import read_metadata, validate_schedule
from .document_editions import audiences_for
from .publication_routes import links_for


def expiration(form, zone):
    value = form.get("expires_at", "")
    if not value:
        return None
    try:
        local = datetime.strptime(value, "%Y-%m-%dT%H:%M")
    except ValueError:
        raise ValueError("Choose a valid date and time.") from None
    metadata = dict(time=local.strftime("%H:%M"), zone=zone, fold=form.get("fold"))
    validate_schedule(local.date(), metadata)
    instant = local.replace(
        tzinfo=ZoneInfo(zone), fold=metadata.get("fold", 0)
    ).astimezone(timezone.utc)
    if instant <= datetime.now(timezone.utc):
        raise ValueError("Choose a future expiry or clear the date and time.")
    return instant.strftime("%Y-%m-%d %H:%M:%S")


def apply_change(db, service_id, owner, link, form, zone, team=None):
    action = form.get("action")
    if action not in {"update", "rotate", "revoke", "duplicate"}:
        abort(400)
    if action in {"rotate", "revoke"} and not form.get("confirm"):
        raise ValueError("Confirm that the old link should stop working.")
    statements = []
    key = link["id"]
    if key == "legacy":
        # Adopt an old live URL only at the first management operation.
        # No earlier application can then serve it without its new protection.
        key = uuid.uuid4().hex
        statements.extend(
            [
                SQL(
                    """insert into service_links(id,service_id,share_uuid,created_at,default_live)
                select ?,l.service_id,l.share_uuid,coalesce(l.created_at,CURRENT_TIMESTAMP),1
                from service_shares l join services s on s.id=l.service_id
                where l.service_id=? and s.user_id=? and l.share_uuid=?""",
                    (key, service_id, owner, link["share_uuid"]),
                ),
                SQL(
                    """delete from service_shares where service_id=? and share_uuid=?
                and exists(select 1 from service_links where id=?)""",
                    (service_id, link["share_uuid"], key),
                ),
            ]
        )
    where = """where id=? and service_id=? and generation=? and revoked_at is null
         and exists(select 1 from services where id=? and user_id=?)"""
    condition = (key, service_id, link["generation"], service_id, owner)
    if team:
        from .team_approval import _authority, _guard

        where += " and " + _authority("publish")
        condition += _guard(team)
    if action == "duplicate":
        if link["expired"]:
            raise ValueError("Change the expiry before making another link.")
        try:
            nonce = uuid.UUID(form.get("request_id", "")).hex
        except ValueError:
            abort(400)
        key = uuid.uuid4().hex
        statements.append(
            SQL(
                """insert into service_links(id,service_id,edition_id,share_uuid,password_hash,expires_at,label,request_id)
            select ?,service_id,edition_id,?,password_hash,expires_at,?,? from service_links """
                + where
                + " on conflict(service_id,request_id) do nothing",
                (key, str(uuid.uuid4()), "Additional link", nonce, *condition),
            )
        )
    else:
        changes = ["generation=generation+1", "attempts=0", "attempt_window=0"]
        params = []
        if action == "update":
            label = form.get("label", link["label"]).strip()
            if len(label) > 80:
                raise ValueError("Use a name of 80 characters or fewer.")
            changes.extend(["label=?", "expires_at=?"])
            params.extend(
                [
                    label,
                    (
                        expiration(form, zone)
                        if "expires_at" in form
                        else link["expires_at"]
                    ),
                ]
            )
            password = form.get("password", "")
            if password and form.get("remove_password"):
                raise ValueError(
                    "Either enter a new password or remove the current password."
                )
            if password:
                if not 8 <= len(password) <= 128 or not password.strip():
                    raise ValueError("Use a password of 8 to 128 characters.")
                changes.append("password_hash=?")
                params.append(hash_password(password))
            elif form.get("remove_password"):
                changes.append("password_hash=null")
        elif action == "rotate":
            changes.append("share_uuid=?")
            params.append(str(uuid.uuid4()))
        else:
            changes.extend(["revoked_at=CURRENT_TIMESTAMP", "password_hash=null"])
        statements.append(
            SQL(
                "update service_links set " + ",".join(changes) + " " + where,
                (*params, *condition),
            )
        )
    if team and action == "duplicate":
        statements.append(
            SQL(
                """insert into service_publications(edition_id,link_id,published_by)
            select edition_id,id,? from service_links where id=?""",
                (g.user["id"], key),
            )
        )
    if not db.batch(statements)[-1].metadata.changes:
        return None
    return key


def _manager(service_id):
    db = get_database_gateway()
    if db.fetch_one(
        "select 1 from services where id=? and user_id=?", (service_id, g.user["id"])
    ):
        return g.user["id"], None
    from .team_services import team_service

    team, service = team_service(service_id)
    if not team["can_publish"]:
        abort(404)
    return service["user_id"], team


def _links(service_id, owner, team):
    links = links_for(service_id, owner)
    if not team:
        return links
    approved = get_database_gateway().fetch_all(
        """select l.id,l.advancing_audience from service_links l
        join service_approvals a on a.edition_id=l.edition_id and a.service_id=l.service_id
        where l.service_id=? and a.approved_at is not null""",
        (service_id,),
    )
    allowed = {row["id"]: row["advancing_audience"] for row in approved}
    return [
        dict(row, continuing=allowed[row["id"]])
        for row in links
        if row["id"] in allowed
    ]


def register_links(bp):
    @bp.route("/service/<int:service_id>/links", methods=["GET", "POST"])
    @login_required
    def manage_links(service_id):
        owner, team = _manager(service_id)
        db = get_database_gateway()
        saved = db.fetch_one(
            "select planning_metadata,title,service_date,rite from services where id=? and user_id=?",
            (service_id, owner),
        )
        if not saved:
            abort(404)
        zone = read_metadata(saved["planning_metadata"]).get("zone") or "UTC"
        rows = _links(service_id, owner, team)
        error = None
        status = 200
        if request.method == "POST":
            form = request.form
            link = next(
                (
                    item
                    for item in rows
                    if item["id"] == form.get("id")
                    and item["share_uuid"] == form.get("token")
                    and item["generation"] == form.get("generation", type=int)
                ),
                None,
            )
            key = None
            if link and form.get("zone") == zone:
                try:
                    key = apply_change(db, service_id, owner, link, form, zone, team)
                except ValueError as exc:
                    error = str(exc)
                    status = 400
            if key:
                messages = {
                    "rotate": "New link ready. Replace any printed QR codes.",
                    "update": "Link settings saved.",
                    "revoke": "Link revoked.",
                    "duplicate": "New link created with the same access settings.",
                }
                flash(messages[form["action"]], "success")
                return redirect(
                    url_for(
                        "main.manage_links",
                        service_id=service_id,
                        _anchor="link-" + key if form["action"] != "revoke" else None,
                    )
                )
            if not error:
                error = (
                    "The link changed. Check the current settings before trying again."
                )
                status = 409
        for row in rows:
            row["request_id"] = uuid.uuid4().hex
            if row["expires_at"]:
                local = (
                    datetime.fromisoformat(row["expires_at"])
                    .replace(tzinfo=timezone.utc)
                    .astimezone(ZoneInfo(zone))
                )
                row["expiry"] = local.strftime("%Y-%m-%dT%H:%M")
                if (
                    local.replace(fold=0).utcoffset()
                    != local.replace(fold=1).utcoffset()
                ):
                    row["fold"] = local.fold
        return (
            render_template(
                "manage_links.html",
                service_id=service_id,
                links=rows,
                team=team,
                audiences=audiences_for(saved["rite"]),
                zone=zone,
                service=saved,
                error=error,
            ),
            status,
        )

    @bp.get("/service/<int:service_id>/links/<key>/qr.png")
    @login_required
    def share_qr(service_id, key):
        import segno

        owner, team = _manager(service_id)

        item = next(
            (
                row
                for row in _links(service_id, owner, team)
                if row["id"] == key and not row["expired"]
            ),
            None,
        )
        if not item:
            abort(404)
        url = url_for("main.shared_text", share_uuid=item["share_uuid"], _external=True)
        image = BytesIO()
        segno.make_qr(url, error="m").save(image, kind="png", scale=12, border=4)
        image.seek(0)
        return send_file(
            image,
            mimetype="image/png",
            download_name="service-qr.png",
            as_attachment="download" in request.args,
        )
