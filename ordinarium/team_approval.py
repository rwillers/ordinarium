"""Parish sign-off applies to a frozen audience copy, never to a moving plan."""

import json
from uuid import UUID, uuid4

from flask import abort, flash, g, redirect, render_template, request, url_for

from .auth_session import login_required
from .db import get_database_gateway
from .document_editions import audiences_for, requested
from .documents import layout_for
from .editions import frozen_payload, owner_fixed_edition, resolve_edition
from .error_pages import render_error
from .offices import OFFICES
from .infrastructure import DatabaseStatement as SQL
from .service_review import digest
from .team_services import team_service


def candidate(service, audience, selected):
    edition = resolve_edition(
        service["id"],
        service["user_id"],
        audience=audience,
        selected=selected,
        layout=layout_for(get_database_gateway(), service["user_id"], service["id"]),
    )
    if not edition:
        abort(404)
    edition["stamp"] = digest([edition["stamp"], edition["context"]])
    return edition


def _authority(grant):
    """Check grants again within the mutation, in case access changed."""
    assert grant in ("edit", "approve", "publish")
    extra = "" if grant == "edit" else " and m.can_" + grant + "=1"
    return (
        """exists(select 1 from parishes p left join workspace_members m
        on m.parish_id=p.id and m.user_id=? and m.status='accepted'
        where p.id=? and (p.owner_id=? or (m.role='editor'"""
        + extra
        + ")))"
    )


def _guard(team):
    return (g.user["id"], team["id"], g.user["id"])


def stages(service):
    rows = get_database_gateway().fetch_all(
        """select a.*,s.rite,u.first_name,u.last_name,r.first_name approver_first,r.last_name approver_last,
        (select max(published_at) from service_publications p where p.edition_id=a.edition_id) published_at
        from service_approvals a join services s on s.id=a.service_id left join users u on u.id=a.submitted_by
        left join users r on r.id=a.approved_by where a.service_id=? order by a.submission_order desc""",
        (service["id"],),
    )
    for row in rows:
        row["title"] = audiences_for(row["rite"])[row["audience"]]
        row["status"] = (
            "Published"
            if row["published_at"]
            else (
                "Approved"
                if row["approved_at"]
                else (
                    "In review"
                    if row["revision"] == service["revision"]
                    else "Superseded"
                )
            )
        )
    return rows


def _notify(sid, team, edition_id, grant):
    assert grant in ("approve", "publish")
    return SQL(
        """insert into team_alerts(service_id,user_id,kind)
        select ?,u.id,'approval' from parishes p join users u on u.deleted_at is null
        left join workspace_members m on m.parish_id=p.id and m.user_id=u.id and m.status='accepted'
        where p.id=? and u.id!=? and (u.id=p.owner_id or m.can_"""
        + grant
        + """=1)
        and exists(select 1 from service_approvals where edition_id=?) and changes()=1""",
        (sid, team["id"], g.user["id"], edition_id),
    )


# A sole owner may self-approve only while no other editor is present.
# Check again inside the insert in case membership changes during preview.
NEEDS_DELEGATE = """exists(select 1 from workspace_members m
    join parishes p on p.id=m.parish_id where p.id=? and p.owner_id=?
    and m.status='accepted' and m.role='editor'
    group by p.id having max(m.can_approve)=0)"""


def _needs_delegate(team):
    return get_database_gateway().fetch_one(
        "select 1 where " + NEEDS_DELEGATE, (team["id"], g.user["id"])
    )


def _submit(db, team, service, edition, selected):
    sid = service["id"]
    key = uuid4().hex
    stamp = edition["stamp"]
    db.batch(
        [
            SQL(
                """insert into service_editions(id,service_id,payload)
            select ?,id,? from services where id=? and user_id=? and revision=?
            and not exists(select 1 from service_approvals where service_id=? and stamp=?) and """
                + _authority("edit")
                + " and not "
                + NEEDS_DELEGATE,
                (
                    key,
                    json.dumps(frozen_payload(edition), ensure_ascii=False),
                    sid,
                    service["user_id"],
                    edition["revision"],
                    sid,
                    stamp,
                    *_guard(team),
                    team["id"],
                    g.user["id"],
                ),
            ),
            SQL(
                """insert into service_approvals(edition_id,service_id,revision,audience,stamp,selected,submitted_by)
             select id,service_id,?,?,?,?,? from service_editions where id=?""",
                (
                    edition["revision"],
                    edition["audience"],
                    stamp,
                    json.dumps(selected),
                    g.user["id"],
                    key,
                ),
            ),
            _notify(sid, team, key, "approve"),
        ]
    )
    saved = db.fetch_one(
        "select edition_id from service_approvals where service_id=? and stamp=?",
        (sid, stamp),
    )
    if not saved:
        return render_error(
            "The plan or your permissions changed. Reload the plan before submitting.",
            409,
        )
    flash(
        (
            "Copy submitted for review."
            if saved["edition_id"] == key
            else "This copy was already submitted."
        ),
        "success",
    )
    return redirect(
        url_for("main.team_edition", service_id=sid, edition_id=saved["edition_id"])
    )


NO_OTHER_EDITOR = """not exists(select 1 from workspace_members where parish_id=?
    and status='accepted' and role='editor')"""


def _approve(db, team, service, item, edition):
    if not team["can_approve"]:
        abort(403)
    actor = g.user["id"]
    own = item["submitted_by"] == actor
    if own and (
        team["role"] != "owner"
        or request.form.get("self_approval") != "yes"
        or not db.fetch_one("select 1 where " + NO_OTHER_EDITOR, (team["id"],))
    ):
        abort(403)
    current = candidate(service, item["audience"], json.loads(item["selected"]))
    if (
        current["blocked"]
        or current["stamp"] != item["stamp"]
        or digest(frozen_payload(current)) != digest(frozen_payload(edition))
    ):
        return render_error(
            "The service changed. Submit a new copy before approval.", 409
        )
    key = item["edition_id"]
    sid = service["id"]
    result = db.batch(
        [
            SQL(
                """update service_approvals set approved_at=CURRENT_TIMESTAMP,approved_by=?,self_approved=?
            where edition_id=? and approved_at is null and exists(select 1 from services
            where id=? and user_id=? and revision=?) and """
                + _authority("approve")
                + (" and " + NO_OTHER_EDITOR if own else ""),
                (
                    actor,
                    int(own),
                    key,
                    sid,
                    service["user_id"],
                    item["revision"],
                    *_guard(team),
                    *((team["id"],) if own else ()),
                ),
            ),
            _notify(sid, team, key, "publish"),
        ]
    )
    if not result[0].metadata.changes:
        return render_error(
            "The review or your permissions changed. Reopen this copy.", 409
        )
    flash("Approved. Publication is a separate step.", "success")
    return redirect(url_for("main.team_edition", service_id=sid, edition_id=key))


def _continuing(db, sid, audience):
    return db.fetch_one(
        """select l.id,l.generation,l.edition_id,a.submission_order,
        coalesce(l.expires_at<=CURRENT_TIMESTAMP,0) expired from service_links l
        join service_approvals a on a.edition_id=l.edition_id and a.service_id=l.service_id
        where l.service_id=?
        and advancing_audience=? and revoked_at is null""",
        (sid, audience),
    )


def _publish(db, team, service, item):
    if not team["can_publish"] or not item["approved_at"]:
        abort(403)
    sid = service["id"]
    audience = item["audience"]
    key = item["edition_id"]
    mode = request.form.get("mode", "fixed")
    if mode not in ("fixed", "continuing", "advance"):
        abort(400)
    try:
        nonce = UUID(request.form.get("request_id", "")).hex
    except ValueError:
        abort(400)
    if mode == "advance":
        link = request.form.get("link")
        write = SQL(
            """update service_links set edition_id=?,generation=generation+1
            where service_id=? and id=? and generation=? and advancing_audience=? and revoked_at is null
            and (expires_at is null or expires_at>CURRENT_TIMESTAMP)
            and not exists(select 1 from service_publications where edition_id=? and link_id=?)
            and (select submission_order from service_approvals where edition_id=service_links.edition_id)
              < (select submission_order from service_approvals where edition_id=?) and """
            + _authority("publish"),
            (
                key,
                sid,
                link,
                request.form.get("generation", type=int),
                audience,
                key,
                link,
                key,
                *_guard(team),
            ),
        )
    else:
        link = uuid4().hex
        write = SQL(
            """insert or ignore into service_links(id,service_id,edition_id,share_uuid,request_id,advancing_audience)
            select ?,?,?,?,?,? where """
            + _authority("publish"),
            (
                link,
                sid,
                key,
                str(uuid4()),
                nonce,
                audience if mode == "continuing" else None,
                *_guard(team),
            ),
        )
    result = db.batch(
        [
            write,
            SQL(
                """insert into service_publications(edition_id,link_id,published_by)
        select edition_id,id,? from service_links where id=? and edition_id=? and changes()=1""",
                (g.user["id"], link, key),
            ),
        ]
    )
    if not result[0].metadata.changes:
        old = db.fetch_one(
            """select id from service_links where service_id=? and edition_id=?
            and request_id=? and revoked_at is null""",
            (sid, key, nonce),
        )
        if not old:
            return render_error(
                "The link changed, expired or already points to a newer copy. Check Manage links before publishing.",
                409,
            )
        link = old["id"]
    flash(
        "Continuing link updated." if mode == "advance" else "Link published.",
        "success",
    )
    return redirect(
        url_for("main.manage_links", service_id=sid, _anchor="link-" + link)
    )


def register_approval(bp):
    bp.add_app_template_global(stages, "team_stages")

    @bp.route("/service/<int:service_id>/approval", methods=["GET", "POST"])
    @login_required
    def team_approval(service_id):
        team, service = team_service(service_id)
        if request.method == "POST" and not team["can_edit"]:
            abort(403)
        edition = None
        notice = None
        status = 200
        needs_delegate = _needs_delegate(team)
        if team["can_edit"]:
            values = request.form if request.method == "POST" else request.args
            audience, selected = (
                requested(values) if "audience" in values else ("bulletin", None)
            )
            edition = candidate(service, audience, selected)
            if request.method == "POST":
                action = values.get("action")
                if action not in ("preview", "submit"):
                    abort(400)
                if action == "preview":
                    notice = "Preview updated. Check the wording below."
                elif needs_delegate:
                    status = 409
                elif values.get("stamp") != edition["stamp"]:
                    if audience != values.get("for_audience") or values.get(
                        "selection"
                    ) != digest(selected):
                        notice = "Preview updated for your choices. Check it before submitting."
                    else:
                        notice = "The service changed. Check the updated preview before submitting."
                        status = 409
                elif edition["blocked"] or not {
                    i["fingerprint"] for i in edition["pending"]
                }.issubset(values.getlist("accepted")):
                    notice = "Resolve or confirm every review item before submitting."
                    status = 409
                else:
                    return _submit(
                        get_database_gateway(), team, service, edition, selected
                    )
        return (
            render_template(
                "team_approval.html",
                team=team,
                service=service,
                edition=edition,
                needs_delegate=needs_delegate,
                selection=(
                    digest([i["token"] for i in edition["choices"] if i["checked"]])
                    if edition
                    else None
                ),
                notice=notice,
                conflict=status == 409,
                stages=stages(service),
                audiences=audiences_for(service["rite"]),
            ),
            status,
        )

    @bp.route(
        "/service/<int:service_id>/approval/<edition_id>", methods=["GET", "POST"]
    )
    @login_required
    def team_edition(service_id, edition_id):
        team, service = team_service(service_id)
        db = get_database_gateway()
        item = next((x for x in stages(service) if x["edition_id"] == edition_id), None)
        if not item:
            abort(404)
        edition = owner_fixed_edition(
            service_id, service["user_id"], edition_id, "share"
        )
        if not edition:
            return render_error(
                "This copy is unavailable. Check the reading sources.", 409
            )
        if request.method == "POST":
            if request.form.get("action") == "approve":
                return _approve(db, team, service, item, edition)
            if request.form.get("action") == "publish":
                return _publish(db, team, service, item)
            abort(400)
        own = item["submitted_by"] == g.user["id"]
        solo = team["role"] == "owner" and db.fetch_one(
            "select 1 where " + NO_OTHER_EDITOR, (team["id"],)
        )
        continuing = (
            _continuing(db, service_id, item["audience"])
            if team["can_publish"]
            else None
        )
        activity = db.fetch_all(
            """select p.published_at,u.first_name,u.last_name,l.advancing_audience
             from service_publications p join service_links l on p.link_id=l.id
             left join users u on u.id=p.published_by where p.edition_id=? order by p.id desc""",
            (edition_id,),
        )
        return render_template(
            "team_edition.html",
            team=team,
            service=service,
            item=item,
            officiants=service["rite"] in OFFICES,
            edition=edition,
            own=own,
            needs_delegate=own and _needs_delegate(team),
            solo=solo,
            continuing=continuing,
            activity=activity,
            nonce=uuid4().hex,
        )
