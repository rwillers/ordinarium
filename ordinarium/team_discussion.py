"""Private, occurrence-scoped conversations. No comment bodies in alerts or snapshots."""

from uuid import uuid4, UUID

from flask import abort, flash, g, jsonify, redirect, render_template, request, url_for

from .auth_session import login_required
from .db import get_database_gateway
from .infrastructure import DatabaseStatement as SQL
from .team_services import occurrences, team_service


# Repeat the membership check in the same write that changes the thread.
EDITOR = """exists(select 1 from parishes p left join workspace_members m
    on m.parish_id=p.id and m.user_id=? and m.status='accepted'
    where p.id=? and (p.owner_id=? or m.role='editor'))"""


def display_name(person):
    return (
        " ".join(filter(None, (person["first_name"], person["last_name"])))
        or "Parish member"
    )


def participants(db, team, service_id):
    """Never use email, defaults-only membership or a different parish's grant."""
    rows = db.fetch_all(
        """select u.id,u.first_name,u.last_name,
        case when p.owner_id=u.id then 'owner' else m.role end as role,
        r.user_id is not null as reviewer
        from parishes p join users u on u.deleted_at is null
        left join workspace_members m on m.parish_id=p.id and m.user_id=u.id and m.status='accepted'
        left join service_reviewers r on r.service_id=? and r.user_id=u.id
        where p.id=? and (p.owner_id=u.id or m.user_id is not null)
        order by u.first_name,u.last_name,u.id""",
        (service_id, team["id"]),
    )
    for row in rows:
        row["name"] = display_name(row)
    return {row["id"]: row for row in rows}


def discussion_context(team, service, sections):
    db = get_database_gateway()
    sid = service["id"]
    current = {row["key"] for row in sections}
    threads = db.fetch_all(
        """select t.*,count(c.id) as total
        from service_threads t left join service_comments c on c.service_id=t.service_id and c.occurrence=t.occurrence
        where t.service_id=? group by t.occurrence order by max(c.id) desc""",
        (sid,),
    )
    history = db.fetch_all(
        """select h.id,h.label,h.created_at,h.kind,u.first_name,u.last_name
        from service_history h left join users u on u.id=h.actor_id where h.service_id=? and h.user_id=?
        order by h.id desc limit 50""",
        (sid, service["user_id"]),
    )
    return dict(
        threads={row["occurrence"]: row for row in threads},
        removed=[row for row in threads if row["occurrence"] not in current],
        people=list(participants(db, team, sid).values()) if team["can_edit"] else [],
        history=history,
    )


def team_alerts():
    if not g.get("user"):
        return []
    actor = g.user["id"]
    return get_database_gateway().fetch_all(
        """select a.id,a.kind,s.service_date,p.name,a.created_at
        from team_alerts a join services s on s.id=a.service_id
        join workspace_resources w on s.user_id=w.resource_id
        join parishes p on p.id=w.parish_id
        left join workspace_members m on m.parish_id=p.id and m.user_id=a.user_id
        where a.user_id=? and (p.owner_id=a.user_id or m.status='accepted')
        order by a.id desc limit 20""",
        (actor,),
    )


def _reviewer(db, team, service):
    if not team["can_edit"]:
        abort(403)
    sid = service["id"]
    guard = (g.user["id"], team["id"], g.user["id"])
    uid = request.form.get("member", type=int)
    member = participants(db, team, sid).get(uid)
    if not member or uid == g.user["id"]:
        abort(404)
    action = request.form.get("action")
    if action == "invite" and member["role"] == "viewer":
        results = db.batch(
            [
                SQL(
                    """insert or ignore into service_reviewers(service_id,user_id,invited_by)
                    select ?,user_id,? from workspace_members where user_id=? and parish_id=?
                    and status='accepted' and role='viewer' and """
                    + EDITOR,
                    (sid, g.user["id"], uid, team["id"], *guard),
                ),
                SQL(
                    "insert into team_alerts(service_id,user_id,kind) select ?,?,'review' where changes()=1",
                    (sid, uid),
                ),
            ]
        )
        if not results[0].metadata.changes:
            return _problem(
                "The team or review request changed. Check the current reviewers."
            )
        flash("Review requested in Ordinarium.", "success")
    elif action == "remove":
        # The reviewer deletion trigger removes the associated review notice.
        result = db.execute(
            "delete from service_reviewers where service_id=? and user_id=? and "
            + EDITOR,
            (sid, uid, *guard),
        )
        if not result.changes:
            return _problem(
                "The team or review request changed. Check the current reviewers."
            )
        flash("Reviewer access removed.", "success")
    else:
        abort(400)
    return redirect(
        url_for("main.team_plan", service_id=sid, _anchor="team-discussion")
    )


def _thread(db, team, service):
    sid = service["id"]
    actor = g.user["id"]
    key = request.args.get("section", "")
    section = next((row for row in occurrences(service) if row["key"] == key), None)
    thread = db.fetch_one(
        """select t.*,u.first_name,u.last_name from service_threads t
            left join users u on u.id=t.resolved_by where t.service_id=? and t.occurrence=?""",
        (sid, key),
    )
    if not section and not thread:
        abort(404)
    people = participants(db, team, sid)
    editable = team["can_edit"]
    allowed = editable or bool(people.get(actor, {}).get("reviewer") and thread)
    if not thread and not editable:
        abort(403)
    comments = db.fetch_all(
        """select c.*,u.first_name,u.last_name,m.first_name as mention_first,m.last_name as mention_last
        from service_comments c left join users u on u.id=c.author_id left join users m on m.id=c.mention_id
        where c.service_id=? and c.occurrence=? order by c.id""",
        (sid, key),
    )
    if request.method == "GET":
        return render_template(
            "team_thread.html",
            team=team,
            service=service,
            section=section,
            key=key,
            thread=thread,
            comments=comments,
            allowed=allowed,
            people=people,
            nonce=uuid4().hex,
            partial=request.headers.get("X-Discussion") == "1",
        )
    if not allowed:
        abort(403)
    action = request.form.get("action")
    guard = (actor, team["id"], actor)
    if action in ("resolve", "reopen"):
        if not editable:
            abort(403)
        resolving = action == "resolve"
        result = db.execute(
            """update service_threads set
            resolved_at=case when ? then CURRENT_TIMESTAMP end,resolved_by=?
            where service_id=? and occurrence=? and (resolved_at is null)=?
            and (select max(id) from service_comments where service_id=? and occurrence=?)=? and """
            + EDITOR,
            (
                int(resolving),
                actor if resolving else None,
                sid,
                key,
                int(resolving),
                sid,
                key,
                request.form.get("latest", type=int),
                *guard,
            ),
        )
        if not result.changes:
            return _problem(
                "The discussion changed. Reopen it to read the latest comments."
            )
    elif action == "comment":
        if not section or thread and thread["resolved_at"]:
            return _problem(
                "This discussion was resolved or its section was removed. Copy your draft before closing."
            )
        if not thread and request.form.get("revision", type=int) != service["revision"]:
            return _problem(
                "The service changed. Copy your draft and check the section before starting a discussion."
            )
        message = request.form.get("body", "").strip()
        if not 1 <= len(message) <= 4000:
            return _problem("Write a comment of up to 4,000 characters.", 400)
        mention = request.form.get("mention", type=int)
        if mention is not None and (mention not in people or mention == actor):
            return _problem("Choose a current parish member to mention.", 400)
        try:
            nonce = UUID(request.form.get("request_id", "")).hex
        except ValueError:
            abort(400)
        # Replies tolerate earlier edits while the section still exists. Pin the
        # revision checked by occurrences() until this insert, so a concurrent
        # removal cannot receive a new reply or generate a notification.
        statements = []
        if not thread:
            statements.append(
                SQL(
                    """insert or ignore into service_threads(service_id,occurrence,title)
                select id,?,? from services where id=? and user_id=? and revision=? and """
                    + EDITOR,
                    (
                        key,
                        section["title"],
                        sid,
                        service["user_id"],
                        service["revision"],
                        *guard,
                    ),
                )
            )
        statements.extend(
            [
                SQL(
                    """insert into service_comments(service_id,occurrence,author_id,body,mention_id,request_id)
                select service_id,occurrence,?,?,?,? from service_threads
                where service_id=? and occurrence=? and resolved_at is null
                and exists(select 1 from services s where s.id=service_threads.service_id
                    and s.user_id=? and s.revision=?)
                and ("""
                    + EDITOR
                    + """ or exists(select 1 from service_reviewers r
                join workspace_members m on m.user_id=r.user_id and m.parish_id=?
                where r.service_id=? and r.user_id=? and m.status='accepted'))
                on conflict(request_id) do nothing""",
                    (
                        actor,
                        message,
                        mention,
                        nonce,
                        sid,
                        key,
                        service["user_id"],
                        service["revision"],
                        *guard,
                        team["id"],
                        sid,
                        actor,
                    ),
                ),
                SQL(
                    """insert into team_alerts(service_id,user_id,kind,occurrence)
                select ?,u.id,case when u.id=? then 'mention' else 'reply' end,?
                from users u join parishes p on p.id=?
                where changes()=1 and u.id!=? and u.deleted_at is null
                and (p.owner_id=u.id or exists(select 1 from workspace_members m
                    where m.parish_id=p.id and m.user_id=u.id and m.status='accepted'))
                and (u.id=? or u.id in (select author_id from service_comments where service_id=? and occurrence=?))""",
                    (sid, mention, key, team["id"], actor, mention, sid, key),
                ),
            ]
        )
        results = db.batch(statements)
        if not results[-2].metadata.changes and not db.fetch_one(
            "select 1 from service_comments where service_id=? and occurrence=? and request_id=? and author_id=? and body=?",
            (sid, key, nonce, actor, message),
        ):
            return _problem(
                "The discussion changed. Copy your draft and reopen the discussion."
            )
    else:
        abort(400)
    return redirect(url_for("main.team_thread", service_id=sid, section=key), 303)


def _problem(message, status=409):
    if request.headers.get("X-Discussion") == "1":
        return jsonify(error=message), status
    from .error_pages import render_error

    return render_error(message, status)


def register_discussion(bp):
    bp.add_app_template_global(discussion_context)
    bp.add_app_template_global(team_alerts)
    bp.add_app_template_global(display_name, "team_person")

    @bp.route("/service/<int:service_id>/discussion", methods=["GET", "POST"])
    @login_required
    def team_thread(service_id):
        team, service = team_service(service_id)
        return _thread(get_database_gateway(), team, service)

    @bp.post("/service/<int:service_id>/reviewers")
    @login_required
    def team_reviewer(service_id):
        team, service = team_service(service_id)
        return _reviewer(get_database_gateway(), team, service)

    @bp.post("/services/alerts/<int:alert_id>")
    @login_required
    def team_alert(alert_id):
        db = get_database_gateway()
        actor = g.user["id"]
        row = db.fetch_one(
            "select * from team_alerts where id=? and user_id=?", (alert_id, actor)
        )
        if not row:
            abort(404)
        sid = row["service_id"]
        team_service(sid)
        db.execute(
            "delete from team_alerts where id=? and user_id=?", (alert_id, actor)
        )
        if row["occurrence"]:
            return redirect(
                url_for("main.team_thread", service_id=sid, section=row["occurrence"])
            )
        return redirect(url_for("main.team_plan", service_id=sid))

    @bp.after_request
    def no_cached_discussion(response):
        if request.endpoint in (
            "main.team_thread",
            "main.team_plan",
            "main.services",
            "main.team_approval",
            "main.team_edition",
        ):
            response.headers["Cache-Control"] = "private, no-store"
        return response
