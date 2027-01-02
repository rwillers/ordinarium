"""Parish plans use isolated storage identities, never member credentials."""

import json
import uuid
from datetime import date

from flask import abort, flash, g, redirect, render_template, request, url_for

from .auth_session import login_required
from .db import get_database_gateway
from .infrastructure import DatabaseStatement as SQL
from .liturgical_calendar import resolve_observance, resolve_season
from .placements import role_for
from .plan_access import EDITOR_PARISH, editor_batch
from .plan_items import build_plan_items
from .plan_tokens import parse_plan_tokens
from .service_copy import (
    COPY_FIELDS,
    REUSABLE,
    configuration_statements,
    load_service_copy_source,
)
from .service_defaults import DEFAULT_RITE
from .service_formatting import full_date
from .service_store import blank_service_payload
from .special_dates import configure, selection
from .planning_time import ScheduleError
from .workspace import access


def team_service(service_id):
    row = get_database_gateway().fetch_one(
        """select s.*,w.parish_id from services s join workspace_resources w
        on w.resource_id=s.user_id where s.id=?""",
        (service_id,),
    )
    if not row:
        abort(404)
    return access(row["parish_id"]), dict(row)


def occurrences(service):
    """Plan tokens survive reorder and recovery. Extra lessons have their own keys."""
    from .service_store import load_service_for_text
    from .plan_tokens import parse_json_object
    from .text_rendering import build_rendered_ordinaries

    sid, owner = service["id"], service["user_id"]
    rows = build_plan_items(
        sid,
        service["rite"],
        parse_plan_tokens(service["text_order"]),
        parse_plan_tokens(service["text_disabled"]),
        options=parse_json_object(service["service_option_values"]),
        user_id=owner,
    )
    saved, data = load_service_for_text(sid, owner)
    from .offices import OFFICES

    if service["rite"] in OFFICES:
        from .office_rendering import resolve_items

        rows = resolve_items(
            rows,
            dict(saved),
            data.get("service_option_values") or {},
            "share",
            planning=True,
        )
    rendered = (
        build_rendered_ordinaries(
            sid,
            saved,
            data,
            user_id=owner,
            stable_choices=True,
            include_metadata=True,
            prepared_items=rows,
            reading_destination="share",
        )
        or {}
    )
    ordered = rendered.get("ordinaries", [])
    # A 1662 plan can display the Decalogue in the Summary of the Law slot.
    # Preserve editorial labels for lessons and repeated placements.
    active_titles = {
        r["token"]: r["title"] for r in ordered if role_for(r["token"]) == "law"
    }
    extras = {r["token"]: r for r in ordered if r["token"].startswith("reading:")}
    if extras:
        by_token = {row["token"]: row for row in rows}
        by_token.update(extras)
        rows = [
            by_token.pop(r["token"]) for r in ordered if r["token"] in by_token
        ] + list(by_token.values())
    return [
        dict(
            key=row["token"],
            token=row["token"],
            title={
                "The Lessons (1)": "First lesson",
                "The Lessons (2)": "Second lesson",
                "The Lessons (Psalter)": "Psalm",
                "The Lessons (Gospel)": "Gospel",
            }.get(
                row.get("detailed_title"),
                active_titles.get(row["token"])
                or row.get("placement_label")
                or row.get("detailed_title")
                or row["title"],
            ),
            disabled=bool(row.get("disabled")),
        )
        for row in rows
    ]


def _editor(pid):
    team = access(pid)
    if not team["can_edit"]:
        abort(404)
    return team


def _library(pid):
    rows = get_database_gateway().fetch_all(
        "select * from workspace_library where parish_id=? order by name collate nocase",
        (pid,),
    )
    for row in rows:
        row["data"] = json.loads(row["content"])
    return rows


def workspace_plans(team):
    db = get_database_gateway()
    plans = db.fetch_all(
        """select s.id,s.title,s.service_date,s.rite from services s
        join workspace_resources w on s.user_id=w.resource_id
        where w.parish_id=? order by s.service_date desc,s.id desc""",
        (team["id"],),
    )
    for plan in plans:
        plan["day"] = full_date(plan["service_date"])
    return plans


def _sources(actor):
    return get_database_gateway().fetch_all(
        """
    select 'service' as kind,id,coalesce(title,rite) as name,service_date as day from services where user_id=?
    union all select 'template',id,name,null from service_templates where user_id=?
    union all select 'element',id,title,null from service_custom_templates where user_id=?
    union all select 'wording',t.id,coalesce(t.detailed_title,t.title,t.type),null from user_text_overrides o
     join texts t on o.text_id=t.id where o.user_id=? order by name""",
        (actor,) * 4,
    )


def _snapshot(db, actor, kind, source_id):
    from .planning_defaults import parish_snapshot

    if kind == "service":
        source = load_service_copy_source(db, source_id, actor) or abort(404)
        snap = parish_snapshot(source, str(source_id))
        saved = source["service"]
        snap["service"].update(
            {
                k: saved[k]
                for k in ("title", "service_date", "observance_handle", "season")
            }
        )
        for k in ("lesson_overrides", "proper_overrides", "offertory_sentence_id"):
            snap[k] = source[k]
        return snap
    if kind == "template":
        row = db.fetch_one(
            "select configuration from service_templates where user_id=? and id=?",
            (actor, source_id),
        ) or abort(404)
        snap = parish_snapshot(json.loads(row["configuration"]), str(source_id))
        snap.pop("settings", None)
        return snap
    if kind == "element":
        return db.fetch_one(
            "select text from service_custom_templates where id=? and user_id=?",
            (source_id, actor),
        ) or abort(404)
    if kind == "wording":
        return (
            db.fetch_one(
                """select text_id,replacement_text,base_text_hash from user_text_overrides
            where user_id=? and text_id=?""",
                (actor, source_id),
            )
            or abort(404)
        )
    abort(400)


def _create(team, source, base, wording, fields=REUSABLE):
    db = get_database_gateway()
    sid = db.allocate_id("services")
    # A reserved negative key keeps personal IDs and service scopes disjoint.
    # No credentials or login. The tombstone also excludes the row from invitations.
    owner = -sid
    payload = blank_service_payload(owner)
    payload.update(base)
    if payload["service_date"]:
        day = date.fromisoformat(payload["service_date"])
        payload["season"] = payload["season"] or resolve_season(day)
        observance = resolve_observance(day, payload["observance_handle"])
        if observance:
            payload["observance_handle"] = (
                payload["observance_handle"] or observance.handle
            )
            payload["title"] = (
                payload["title"]
                or observance.name
                or observance.alternative_name
                or None
            )
        from .offices import OFFICES, office_title

        if payload["rite"] in OFFICES and not base.get("title"):
            payload["title"] = office_title(payload["rite"], observance)
    payload["planning_metadata"] = {"zone": team["zone"]}
    statements = [
        SQL(
            "insert into users(id,email,deleted_at) values(?,?,CURRENT_TIMESTAMP)",
            (owner, f"{uuid.uuid4().hex}@workspace.invalid"),
        ),
        SQL(
            "insert into workspace_resources(resource_id,parish_id) values(?,("
            + EDITOR_PARISH
            + "))",
            (owner, g.user["id"], team["id"]),
        ),
    ]
    if source:
        statements.extend(
            configuration_statements(db, owner, source, sid, payload, fields, new=True)
        )
    else:
        from .service_store import service_insert_statement

        statements.append(service_insert_statement(sid, payload))
    for item in wording:
        statements.append(_wording_statement(owner, item))
    editor_batch(db, statements, owner, team["id"])
    return redirect(url_for("main.service", service_id=sid))


def _wording_statement(owner, item):
    return SQL(
        """insert into user_text_overrides(user_id,text_id,replacement_text,base_text_hash)
        values(?,?,?,?) on conflict(user_id,text_id) do update set replacement_text=excluded.replacement_text,
        base_text_hash=excluded.base_text_hash,updated_at=CURRENT_TIMESTAMP""",
        (owner, item["text_id"], item["replacement_text"], item["base_text_hash"]),
    )


def register_team_services(bp):
    from .service_options import load_rite_options
    from .service_review import digest

    bp.add_app_template_global(workspace_plans)
    bp.add_app_template_global(_library, "parish_library")
    bp.add_app_template_global(load_rite_options, "team_rites")
    bp.add_app_template_global(full_date, "team_day")

    @bp.after_request
    def protect_shared_plans(response):
        if g.get("plan_team") or request.endpoint == "main.team_plan":
            response.headers["Cache-Control"] = "private, no-store"
        return response

    @bp.route("/workspaces/<parish_id>/new", methods=["POST", "GET"])
    @login_required
    def team_new(parish_id):
        team = _editor(parish_id)
        library = _library(parish_id)
        error = None
        if request.method == "POST":
            start = request.form.get("start", "")
            chosen = start[9:] if start.startswith("template:") else None
            source = next(
                (
                    r["data"]
                    for r in library
                    if r["kind"] == "template" and r["id"] == chosen
                ),
                None,
            )
            if chosen and not source:
                abort(409)
            rite = source["service"]["rite"] if source else start.removeprefix("rite:")
            rite, requested = selection(rite)
            day = request.form.get("day")
            title = request.form.get("title", "").strip()
            try:
                if day:
                    day = date.fromisoformat(day).isoformat()
                if rite not in load_rite_options() or len(title) > 120:
                    raise ValueError
                base = dict(rite=rite, title=title or None, service_date=day or None)
                configure(base, requested, source)
                from . import pastoral

                if (
                    not day
                    and base.get("service_option_values", {}).get("special.rite")
                    in pastoral.TITLES
                ):
                    raise ScheduleError("Choose a date for this pastoral service.")
                if title:
                    base["title"] = title
            except ScheduleError as exc:
                error = exc.user_message
            except ValueError:
                error = "Check the date, rite and service title."
            else:
                return _create(
                    team,
                    source,
                    base,
                    [
                        r["data"]
                        for r in library
                        if r["kind"] == "wording"
                        and r["id"] in request.form.getlist("wording")
                    ],
                )
        return render_template("team_new.html", team=team, library=library, error=error)

    @bp.route("/workspaces/<parish_id>/copy", methods=["POST", "GET"])
    @login_required
    def team_copy(parish_id):
        team = _editor(parish_id)
        actor = g.user["id"]
        db = get_database_gateway()
        choices = _sources(actor)
        key = request.form.get("source", "")
        selected = next((r for r in choices if f"{r['kind']}:{r['id']}" == key), None)
        data = stamp = None
        if request.method == "POST":
            if not selected:
                abort(404)
            kind = selected["kind"]
            data = _snapshot(db, actor, kind, selected["id"])
            stamp = digest([actor, parish_id, key, data, selected["name"]])
            if request.form.get("confirm"):
                if request.form.get("stamp") != stamp:
                    flash("The original changed. Check this copy again.", "error")
                elif kind == "service":
                    return _create(team, data, data["service"], [], COPY_FIELDS)
                else:
                    name = request.form.get("name", "").strip()
                    if not name or len(name) > 120:
                        abort(400)
                    result = db.execute(
                        """insert into workspace_library(id,parish_id,kind,name,content)
                        select ?,?,?,?,? where exists("""
                        + EDITOR_PARISH
                        + """) on conflict(parish_id,kind,name) do nothing""",
                        (
                            uuid.uuid4().hex,
                            parish_id,
                            kind,
                            name,
                            json.dumps(data),
                            actor,
                            parish_id,
                        ),
                    )
                    if result.changes:
                        flash("Added to the parish library.", "success")
                        return redirect(
                            url_for(
                                "main.workspace", parish_id=parish_id, _anchor="library"
                            )
                        )
                    flash("This name is in use. Choose another name.", "error")
        return render_template(
            "team_copy.html",
            team=team,
            choices=choices,
            selected=selected,
            data=data,
            key=key,
            stamp=stamp,
        )

    @bp.post("/workspaces/<parish_id>/library/<item_id>/remove")
    @login_required
    def remove_library_item(parish_id, item_id):
        _editor(parish_id)
        get_database_gateway().execute(
            "delete from workspace_library where parish_id=? and id=? and exists("
            + EDITOR_PARISH
            + ")",
            (parish_id, item_id, g.user["id"], parish_id),
        )
        return redirect(
            url_for("main.workspace", parish_id=parish_id, _anchor="library")
        )

    @bp.get("/service/<int:service_id>/team")
    @login_required
    def team_plan(service_id):
        team, service = team_service(service_id)
        return render_template(
            "team_plan.html",
            team=team,
            service=service,
            service_id=service_id,
            sections=occurrences(service),
            day=full_date(service["service_date"]),
            library=_library(team["id"]),
        )

    @bp.post("/service/<int:service_id>/wording/<item_id>")
    @login_required
    def team_wording(service_id, item_id):
        from .service_history import checkpoint, run_guarded

        team, service = team_service(service_id)
        if not team["can_edit"]:
            abort(404)
        db = get_database_gateway()
        item = next(
            (
                r["data"]
                for r in _library(team["id"])
                if r["id"] == item_id and r["kind"] == "wording"
            ),
            None,
        )
        if not item:
            abort(404)
        revision = request.form.get("revision", type=int)
        if revision != service["revision"]:
            abort(409)
        owner = service["user_id"]
        statements = checkpoint(owner, service_id, revision, "Before parish wording")
        statements.extend(
            [
                _wording_statement(owner, item),
                SQL(
                    "update services set revision=revision+1,updated_at=CURRENT_TIMESTAMP where id=? and user_id=?",
                    (service_id, owner),
                ),
            ]
        )
        run_guarded(db, statements, {service_id: revision}, owner)
        return redirect(url_for("main.service_view", service_id=service_id))
