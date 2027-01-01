"""Explicit parish access independent of a person's preferred service defaults."""

import secrets

from flask import abort, flash, g, redirect, render_template, request, url_for

from .auth_session import login_required
from .db import get_database_gateway
from .infrastructure import DatabaseStatement as SQL


def access_for(db, parish_id, user_id):
    """Check current membership for the actual actor, including at job execution."""
    row = db.fetch_one(
        """select p.id,p.name,p.zone,p.owner_id,m.role,m.can_approve,m.can_publish,m.can_coordinate
        from parishes p join users o on p.owner_id=o.id and o.deleted_at is null
        join users u on u.id=? and u.deleted_at is null
        left join workspace_members m on m.parish_id=p.id and m.user_id=u.id
        where p.id=? and (p.owner_id=u.id or m.status='accepted')""",
        (user_id, parish_id),
    )
    if not row:
        return None
    owner = row["owner_id"] == user_id
    if owner:
        row["role"] = "owner"
    row["can_edit"] = owner or row["role"] == "editor"
    for permission in ("can_approve", "can_publish", "can_coordinate"):
        row[permission] = owner or (row["can_edit"] and bool(row[permission]))
    return row


def access(parish_id):
    return access_for(get_database_gateway(), parish_id, g.user["id"]) or abort(404)


def _choices():
    return get_database_gateway().fetch_all(
        """select p.id,p.name,p.owner_id,u.email,m.status,m.role,m.transfer_pending,
           m.revision,m.can_approve,m.can_publish,m.can_coordinate
           from parishes p join users u on u.id=p.owner_id and u.deleted_at is null
           left join workspace_members m on m.parish_id=p.id and m.user_id=?
           where p.owner_id=? or m.user_id is not null order by p.name,p.id""",
        (g.user["id"], g.user["id"]),
    )


def _transfer(db, pid, actor, revision):
    # Guard the complete batch by the pending invitation and the new ownership.
    # Keep the recipient's preferred defaults. Move parish document settings only.
    condition = """exists(select 1 from workspace_members m join parishes p
        on p.id=m.parish_id where m.parish_id=? and m.user_id=? and m.revision=?
        and m.transfer_pending=1 and p.owner_id=m.user_id)"""
    params = (pid, actor, revision)
    owner = db.fetch_one("select owner_id from parishes where id=?", (pid,))
    if not owner:
        abort(404)
    previous = owner["owner_id"]
    result = db.batch(
        [
            SQL(
                """update parishes set owner_id=? where id=? and owner_id=? and exists
            (select 1 from workspace_members m join users u on u.id=m.user_id
            where m.parish_id=parishes.id and m.user_id=? and m.revision=?
            and m.status='accepted' and m.transfer_pending=1 and u.deleted_at is null)""",
                (actor, pid, previous, actor, revision),
            ),
            SQL(
                """insert into parish_memberships(parish_id,user_id,status)
            select ?,?,'inactive' where """
                + condition
                + """
            on conflict(parish_id,user_id) do update set status='inactive' where status='invited'""",
                (pid, actor, *params),
            ),
            SQL(
                """update planning_library set user_id=? where user_id=? and kind='documents'
            and key=? and """
                + condition,
                (actor, previous, "parish:" + pid, *params),
            ),
            SQL(
                """delete from workspace_members where parish_id=? and user_id=? and """
                + condition,
                (pid, actor, *params),
            ),
        ]
    )
    return result[0].metadata.changes


def _grants(form):
    role = form.get("role")
    if role not in ("viewer", "editor"):
        abort(400)
    return role, *(
        int(role == "editor" and key in form)
        for key in ("can_approve", "can_publish", "can_coordinate")
    )


def _manage(db, pid, actor, form):
    action = form.get("action")
    # A new invitation gets a fresh revision, even after removal and reinvitation.
    guard = "exists(select 1 from parishes where id=? and owner_id=?)"
    if action == "invite":
        email = form.get("email", "").strip()
        if not email or len(email) > 320:
            abort(400)
        sent = db.execute(
            """insert into workspace_members
            (parish_id,user_id,role,can_approve,can_publish,can_coordinate,revision)
            select ?,id,?,?,?,?,? from users where lower(email)=lower(?) and id<>?
            and deleted_at is null and (select count(*) from users where lower(email)=lower(?)
            and deleted_at is null)=1 and """
            + guard
            + """
            on conflict(parish_id,user_id) do nothing""",
            (
                pid,
                *_grants(form),
                secrets.randbits(48),
                email,
                actor,
                email,
                pid,
                actor,
            ),
        )
        if sent.changes:
            flash("Invitation added to their Settings. No email was sent.", "success")
        else:
            flash(
                "No invitation added. Check the team list and confirm the address on their Ordinarium account.",
                "error",
            )
        return
    member = form.get("member_id", type=int)
    revision = form.get("revision", type=int)
    if member == actor or member is None or revision is None:
        abort(400)
    where = " where parish_id=? and user_id=? and revision=? and " + guard
    params = (pid, member, revision, pid, actor)
    if action == "remove":
        sql = "delete from workspace_members"
        message = "Workspace access removed. Parish defaults are separate."
    elif action == "role":
        sql = """update workspace_members set role=?,can_approve=?,can_publish=?,
            can_coordinate=?,revision=revision+1"""
        params = (*_grants(form), *params)
        message = "Permissions saved."
    elif action in ("offer", "cancel"):
        sql = "update workspace_members set transfer_pending=?,revision=revision+1"
        where += " and status='accepted'"
        if action == "offer":
            where += " and not exists(select 1 from workspace_members where parish_id=? and transfer_pending=1)"
            params = (*params, pid)
        params = (int(action == "offer"), *params)
        message = (
            "Ownership offered. You remain the owner until they accept."
            if action == "offer"
            else "Transfer cancelled."
        )
    else:
        abort(400)
    if db.execute(sql + where, params).changes:
        flash(message, "success")
    else:
        flash(
            "This team changed. Check the current permissions and try again.", "error"
        )


def register_workspace(bp):
    bp.add_app_template_global(_choices, "workspace_choices")

    @bp.after_request
    def private_workspaces(response):
        if request.path.startswith("/workspaces/") or request.endpoint in {
            "main.services",
            "main.settings",
        }:
            response.headers["Cache-Control"] = "private, no-store"
        return response

    @bp.get("/workspaces/<parish_id>")
    @login_required
    def workspace(parish_id):
        return render_template("workspace.html", team=access(parish_id))

    @bp.route("/workspaces/<parish_id>/team", methods=["GET", "POST"])
    @login_required
    def workspace_team(parish_id):
        team = access(parish_id)
        if team["role"] != "owner":
            abort(404)
        db = get_database_gateway()
        if request.method == "POST":
            _manage(db, parish_id, g.user["id"], request.form)
            return redirect(url_for("main.workspace_team", parish_id=parish_id))
        members = db.fetch_all(
            """select m.*,u.email from workspace_members m join users u on u.id=m.user_id
            where m.parish_id=? and u.deleted_at is null order by m.status,u.email""",
            (parish_id,),
        )
        return render_template("workspace_team.html", team=team, members=members)

    @bp.post("/workspaces/<parish_id>/membership")
    @login_required
    def workspace_membership(parish_id):
        db = get_database_gateway()
        actor = g.user["id"]
        action = request.form.get("action")
        revision = request.form.get("revision", type=int)
        if revision is None:
            abort(400)
        commands = {
            "accept": "update workspace_members set status='accepted',revision=revision+1",
            "leave": "delete from workspace_members",
            "decline": "delete from workspace_members",
            "decline_transfer": "update workspace_members set transfer_pending=0,revision=revision+1",
        }
        if action == "accept_transfer":
            changed = _transfer(db, parish_id, actor, revision)
        elif action in commands:
            status = "invited" if action in ("accept", "decline") else "accepted"
            changed = db.execute(
                commands[action]
                + """ where parish_id=? and user_id=? and revision=? and status=?
                and exists(select 1 from parishes p join users u on p.owner_id=u.id
                  where p.id=? and p.owner_id<>? and u.deleted_at is null)""",
                (parish_id, actor, revision, status, parish_id, actor),
            ).changes
        else:
            abort(400)
        if not changed:
            abort(404)
        if action in ("accept", "accept_transfer"):
            flash(
                (
                    "You now own this parish."
                    if action == "accept_transfer"
                    else "Workspace invitation accepted."
                ),
                "success",
            )
            return redirect(url_for("main.workspace", parish_id=parish_id))
        flash("Workspace membership updated.", "success")
        return redirect(url_for("main.settings", _anchor="workspaces"))
