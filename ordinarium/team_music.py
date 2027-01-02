"""Service music references and separately authorized rehearsal instructions."""

from collections import defaultdict
import re
from uuid import uuid4

from flask import abort, flash, g, redirect, request, url_for

from .auth_session import login_required
from .db import get_database_gateway
from .infrastructure import DatabaseStatement as SQL
from .service_history import checkpoint, run_guarded
from .team_ministry import field
from .team_services import team_service, occurrences


def music_items(service_id):
    return get_database_gateway().fetch_all(
        """select * from service_music where service_id=? order by created_at,rowid""",
        (service_id,),
    )


def _literal(value):
    # These are plain metadata fields, even on Markdown-capable surfaces.
    return re.sub(r"([\\`*_{}\[\]()<>#!|~])", lambda m: f"&#{ord(m[0])};", value)


def _entry(item):
    title = " · ".join(filter(None, (item["number"], item["title"])))
    text = " · ".join(
        filter(
            None, (("Tune: " + item["tune"]) if item["tune"] else "", item["credit"])
        )
    )
    return dict(
        token="music:" + item["id"],
        type="custom",
        title=_literal(title),
        text=_literal(text),
    )


def with_music(service, sections, context, audience):
    """Only use anchors actually present in this edition. Leave frozen inputs intact."""
    if audience not in ("bulletin", "musician"):
        return context
    enabled = {s["key"] for s in sections if not s["disabled"]}
    groups = defaultdict(list)
    for item in music_items(service["id"]):
        if item[audience] and item["occurrence_key"] in enabled:
            groups[item["occurrence_key"], item["placement"]].append(_entry(item))
    if not groups:
        return context
    rows = []
    previous = None
    for source in context["ordinaries"]:
        token = source["token"]
        before = groups[token, "before"]
        after = groups[token, "after"]
        if before and previous:
            _retarget(previous, source, before[0], audience)
        rows.extend(before)
        previous = dict(source)
        if after:
            _retarget(previous, None, after[0], audience)
        rows.append(previous)
        rows.extend(after)
    return dict(context, ordinaries=rows)


def _retarget(row, following, music, audience):
    if audience != "musician" or row.get("type") == "custom":
        return
    text = row.get("text", "")
    marker = "\n\n**Next · "
    if marker in text and text.endswith("**"):
        base, _, end = text.rpartition(marker)
        if not following or end == following["title"] + "**":
            row["text"] = base + marker + music["title"] + "**"


def my_cues(service_id):
    actor = g.user["id"]
    return get_database_gateway().fetch_all(
        """select c.*,m.title,m.placement,m.occurrence_key,a.position,
    coalesce(nullif(trim(coalesce(u.first_name,'')||' '||coalesce(u.last_name,'')),''),u.email) as recipient
    from rehearsal_cues c join service_music m on c.music_id=m.id
    join ministry_assignments a on a.id=c.assignment_id and a.service_id=m.service_id
    join users u on u.id=a.user_id
    where m.service_id=? and a.ministry='musician' and a.status='accepted' and (a.user_id=? or c.author_id=?)
    order by m.created_at,m.id,a.position""",
        (service_id, actor, actor),
    )


def _cue(db, service_id, key, action):
    person = field("assignment", 32)
    actor = g.user["id"]
    guard = """ and exists(select 1 from services s join workspace_resources w on s.user_id=w.resource_id
    join parishes p on p.id=w.parish_id join users u on u.id=p.owner_id and u.deleted_at is null
    left join workspace_members m on m.parish_id=p.id and m.user_id=? and m.status='accepted'
    where s.id=? and (p.owner_id=? or (m.role='editor' and m.can_coordinate=1)))"""
    if action == "remove_cue":
        result = db.execute(
            "delete from rehearsal_cues where music_id=? and assignment_id=? and author_id=?"
            + guard,
            (key, person, actor, actor, service_id, actor),
        )
    else:
        result = db.execute(
            """insert into rehearsal_cues(music_id,assignment_id,author_id,body)
        select ?,id,?,? from ministry_assignments where service_id=? and id=? and ministry='musician' and status='accepted'"""
            + guard
            + """
        on conflict(music_id,assignment_id,author_id) do update set body=excluded.body""",
            (
                key,
                actor,
                field("cue", 1200),
                service_id,
                person,
                actor,
                service_id,
                actor,
            ),
        )
    if not result.changes:
        abort(404)
    flash("Private rehearsal cue updated.", "success")


def _details(service):
    token = field("section", 200)
    position = field("placement", 8)
    if position not in ("before", "after") or not any(
        s["key"] == token and not s["disabled"] for s in occurrences(service)
    ):
        abort(409)
    title = field("title", 140)
    number = field("number", 30, False)
    tune = field("tune", 100, False)
    credit = field("credit", 320, False)
    if any("\n" in value or "\r" in value for value in (title, number, tune, credit)):
        abort(400)
    return (
        token,
        position,
        title,
        number,
        tune,
        credit,
        int(request.form.get("bulletin") == "yes"),
        int(request.form.get("musician") == "yes"),
    )


def register_music(bp):
    bp.add_app_template_global(music_items, "music_items")
    bp.add_app_template_global(my_cues, "my_cues")

    @bp.post("/team/services/<int:service_id>/music")
    @login_required
    def manage_music(service_id):
        team, service = team_service(service_id)
        if not team["can_edit"]:
            abort(404)
        action = field("action", 16)
        db = get_database_gateway()
        key = uuid4().hex if action == "add" else field("music", 32)
        if action != "add" and not any(m["id"] == key for m in music_items(service_id)):
            abort(404)
        if action in ("cue", "remove_cue"):
            if not team["can_coordinate"]:
                abort(404)
            _cue(db, service_id, key, action)
        else:
            revision = request.form.get("revision", type=int)
            if revision != service["revision"]:
                abort(409)
            if action == "add":
                change = SQL(
                    """insert into service_music(id,service_id,occurrence_key,placement,title,number,tune,credit,bulletin,musician)
                values(?,?,?,?,?,?,?,?,?,?)""",
                    (key, service_id, *_details(service)),
                )
            elif action == "edit":
                change = SQL(
                    """update service_music set occurrence_key=?,placement=?,title=?,number=?,tune=?,credit=?,bulletin=?,musician=?
                where id=? and service_id=?""",
                    (*_details(service), key, service_id),
                )
            elif action == "remove":
                change = SQL(
                    "delete from service_music where id=? and service_id=?",
                    (key, service_id),
                )
            else:
                abort(400)
            owner = service["user_id"]
            statements = checkpoint(owner, service_id, revision, "Before music change")
            statements.extend(
                [
                    change,
                    SQL(
                        "update services set revision=revision+1,updated_at=CURRENT_TIMESTAMP where id=? and user_id=?",
                        (service_id, owner),
                    ),
                ]
            )
            run_guarded(db, statements, {service_id: revision}, owner)
            flash("Music updated in this draft.", "success")
        return redirect(
            url_for("main.team_plan", service_id=service_id, _anchor="music")
        )
