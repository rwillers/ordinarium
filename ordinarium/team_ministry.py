"""Private, service-specific participation without granting workspace access."""

from collections import defaultdict
from uuid import uuid4

from flask import abort, flash, g, redirect, render_template, request, url_for

from .auth_session import login_required
from .db import get_database_gateway
from .offices import OFFICES
from .editions import owner_fixed_edition, resolve_edition
from .team_services import occurrences, team_service
from .workspace import access_for

MINISTRIES = {"clergy": "Clergy", "reader": "Reader", "musician": "Musician"}


# Repeat the membership check at the write, after any preview or rendering.
COORDINATOR = """exists(select 1 from services s
    join workspace_resources w on w.resource_id=s.user_id
    join parishes p on p.id=w.parish_id
    join users actor on actor.id=? and actor.deleted_at is null
    left join workspace_members m on m.parish_id=p.id and m.user_id=actor.id
    where s.id=? and (p.owner_id=actor.id or
      (m.status='accepted' and m.role='editor' and m.can_coordinate=1)))"""


def ministries_for(rite):
    # Keep the assignment key stable. This view does not confer ordination.
    return {**MINISTRIES, "clergy": "Officiant"} if rite in OFFICES else MINISTRIES


def field(name, limit, required=True):
    value = request.form.get(name, "").strip()
    if len(value) > limit or (required and not value):
        abort(400)
    return value


def _my_assignments():
    return get_database_gateway().fetch_all(
        """select a.id, a.ministry,a.service_id,a.position,a.status,p.name,s.service_date,s.title,s.rite
        from ministry_assignments a join services s on s.id=a.service_id
        join workspace_resources w on w.resource_id=s.user_id
        join parishes p on p.id=w.parish_id
        join users owner on owner.id=p.owner_id and owner.deleted_at is null
        where a.user_id=? and a.status in ('accepted','invited')
        order by a.status desc,s.service_date,a.position""",
        (g.user["id"],),
    )


def assignments(service_id):
    """Disambiguate matching names only in coordinator-facing rosters."""
    rows = get_database_gateway().fetch_all(
        """select a.*,u.email,coalesce(nullif(trim(coalesce(u.first_name,'')||' '||coalesce(u.last_name,'')),''),u.email) as name
        from ministry_assignments a left join users u on u.id=a.user_id
        where a.service_id=? and u.deleted_at is null order by a.created_at,a.id""",
        (service_id,),
    )

    names = defaultdict(set)
    for row in rows:
        if row["name"]:
            row["name"] = " ".join(row["name"].split())
            names[row["name"].casefold()].add(row["user_id"])
    for row in rows:
        address = row.pop("email")
        if (
            row["name"]
            and len(names[row["name"].casefold()]) > 1
            and row["name"] != address
        ):
            row["name"] = f"{row['name']} ({address})"
    return rows


def invite(service_id, ministry, position):
    if ministry not in MINISTRIES:
        abort(400)
    db = get_database_gateway()
    email = field("email", 254)
    actor = g.user["id"]
    key = uuid4().hex
    result = db.execute(
        """insert into ministry_assignments(id,service_id,ministry,user_id,status,position,invited_by)
        select ?,?,?,id,'invited',?,? from users where lower(email)=lower(?)
        and deleted_at is null and id>0 and
        (select count(*) from users where lower(email)=lower(?) and deleted_at is null and id>0)=1
        and """
        + COORDINATOR
        + """
        on conflict(service_id,ministry,user_id) do nothing""",
        (key, service_id, ministry, position, actor, email, email, actor, service_id),
    )
    if not result.changes:
        if not db.fetch_one("select 1 where " + COORDINATOR, (actor, service_id)):
            abort(404)
        flash(
            "No invitation added. Check the participant’s Ordinarium address and existing assignments.",
            "error",
        )
        return None
    flash("Invitation added to their Services page.", "success")
    return key


def _access(service_id, ministry):
    if ministry not in MINISTRIES:
        abort(404)
    db = get_database_gateway()
    actor = g.user["id"]
    service = db.fetch_one(
        """select s.*,p.id as parish_id,p.name as parish_name
        from services s join workspace_resources w on w.resource_id=s.user_id
        join parishes p on p.id=w.parish_id join users owner on owner.id=p.owner_id
        where s.id=? and owner.deleted_at is null""",
        (service_id,),
    )
    if not service:
        abort(404)
    team = access_for(db, service["parish_id"], actor)
    coordinator = bool(team and team["can_coordinate"])
    own = db.fetch_one(
        """select id from ministry_assignments where service_id=? and ministry=? and user_id=? and status='accepted'""",
        (service_id, ministry, actor),
    )
    if not coordinator and not own:
        abort(404)
    return service, coordinator


def _notes(service_id, ministry):
    actor = g.user["id"]
    return get_database_gateway().fetch_all(
        """select n.id,n.assignment_id,n.body,n.occurrence_key,n.author_id,n.created_at,a.position,coalesce(nullif(trim(coalesce(u.first_name,'')||' '||coalesce(u.last_name,'')),''),u.email) as recipient
        from ministry_notes n join ministry_assignments a on n.assignment_id=a.id join users u on u.id=a.user_id
        where a.service_id=? and a.ministry=? and a.status='accepted'
        and (n.author_id=? or a.user_id=?) order by n.created_at,n.id""",
        (service_id, ministry, actor, actor),
    )


def register_ministry(bp):
    bp.add_app_template_global(ministries_for, "ministries_for")
    bp.add_app_template_global(_my_assignments, "my_assignments")
    bp.add_app_template_global(assignments, "ministry_assignments")

    @bp.post("/ministry/invitations/<key>")
    @login_required
    def ministry_reply(key):
        status = request.form.get("status")
        if status not in {"accepted", "declined"}:
            abort(400)
        result = get_database_gateway().execute(
            """update ministry_assignments set status=? where id=? and user_id=? and status='invited'""",
            (status, key, g.user["id"]),
        )
        if not result.changes:
            abort(404)
        flash("Invitation " + status + ".", "success")
        return redirect(url_for("main.services", _anchor="my-assignments"))

    @bp.post("/team/services/<int:service_id>/ministry")
    @login_required
    def manage_ministry(service_id):
        team, service = team_service(service_id)
        if not team["can_coordinate"]:
            abort(404)
        if request.form.get("action") == "remove":
            if (
                not get_database_gateway()
                .execute(
                    "delete from ministry_assignments where service_id=? and id=? and "
                    + COORDINATOR,
                    (service_id, field("assignment", 32), g.user["id"], service_id),
                )
                .changes
            ):
                abort(404)
            flash("Assignment and its private instructions removed.", "success")
        elif request.form.get("action") == "invite":
            ministry = field("ministry", 12)
            invite(
                service_id,
                ministry,
                field("position", 80, False)
                or ministries_for(service["rite"]).get(ministry),
            )
        else:
            abort(400)
        return redirect(
            url_for("main.team_plan", service_id=service_id, _anchor="ministry")
        )

    @bp.route("/ministry/<int:service_id>/<ministry>", methods=["GET", "POST"])
    @login_required
    def ministry_view(service_id, ministry):
        service, coordinator = _access(service_id, ministry)
        actor = g.user["id"]
        db = get_database_gateway()
        roles = (
            [
                a
                for a in assignments(service_id)
                if a["ministry"] == ministry and a["status"] == "accepted"
            ]
            if coordinator
            else []
        )
        sections = occurrences(service)
        if request.method == "POST":
            if not coordinator:
                abort(404)
            action = request.form.get("action")
            if action == "delete":
                if not db.execute(
                    """delete from ministry_notes where id=? and author_id=? and assignment_id in
                       (select id from ministry_assignments where service_id=? and ministry=?) and """
                    + COORDINATOR,
                    (field("note", 32), actor, service_id, ministry, actor, service_id),
                ).changes:
                    abort(404)
            elif action == "add":
                section = field("section", 200)
                assignment = field("assignment", 32)
                if not any(s["key"] == section and not s["disabled"] for s in sections):
                    abort(409)
                if not db.execute(
                    """insert into ministry_notes(id,assignment_id,occurrence_key,author_id,body)
                       select ?,id,?,?,? from ministry_assignments
                       where id=? and service_id=? and ministry=? and status='accepted'
                       and exists(select 1 from services where id=? and revision=?)
                       and """
                    + COORDINATOR,
                    (
                        uuid4().hex,
                        section,
                        actor,
                        field("body", 2000),
                        assignment,
                        service_id,
                        ministry,
                        service_id,
                        service["revision"],
                        actor,
                        service_id,
                    ),
                ).changes:
                    abort(404)
            else:
                abort(400)
            return redirect(
                url_for(
                    "main.ministry_view",
                    service_id=service_id,
                    ministry=ministry,
                    copy="draft" if request.args.get("copy") == "draft" else None,
                    _anchor="instructions",
                )
            )
        notes = _notes(service_id, ministry)
        from .service_review import digest

        from .team_music import my_cues

        cues = my_cues(service_id) if ministry == "musician" else []
        audience = "celebrant" if ministry == "clergy" else ministry
        approved = db.fetch_one(
            """select edition_id, revision from service_approvals
               where service_id=? and audience=? and approved_at is not null
               order by submission_order desc limit 1""",
            (service_id, audience),
        )
        viewing_approved = bool(approved and request.args.get("copy") != "draft")
        titles = {s["key"]: s["title"] for s in sections if not s["disabled"]}
        # A draft edit alone should not interrupt someone reading an approved copy.
        stamp = digest(
            [
                actor,
                coordinator,
                roles,
                notes,
                cues,
                approved,
                None if viewing_approved else service["revision"],
                titles if coordinator or cues or notes else None,
            ]
        )
        if request.args.get("access"):
            return (
                "",
                204 if request.args.get("access") == stamp else 409,
                {"Cache-Control": "private, no-store"},
            )
        if viewing_approved:
            edition = owner_fixed_edition(
                service_id, service["user_id"], approved["edition_id"], "share"
            )
        else:
            edition = resolve_edition(
                service_id, service["user_id"], destination="share", audience=audience
            )
        if not edition or edition["audience"] != audience:
            abort(404)
        return (
            render_template(
                "team_ministry.html",
                service_id=service_id,
                parish=service["parish_name"],
                ministry_service=service,
                approved=approved,
                viewing_approved=viewing_approved,
                copy_day=edition["day"],
                ministry=ministry,
                coordinator=coordinator,
                roles=roles,
                notes=notes,
                cues=cues,
                titles=titles,
                stamp=stamp,
                **edition["context"],
            ),
            200,
            {
                "Cache-Control": "private, no-store",
                "X-Robots-Tag": "noindex, noarchive",
            },
        )
