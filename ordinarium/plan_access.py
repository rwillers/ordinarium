"""Resolve only the storage scope. The signed-in actor never changes."""

from flask import abort, g

from .db import get_database_gateway


def plan_owner(service_id, *, read=False):
    """Only explicitly integrated, single-plan handlers may use delegated storage."""
    if getattr(g, "authorized_plan", None) == (service_id, read):
        return g.plan_owner
    db = get_database_gateway()
    row = db.fetch_one("select user_id from services where id=?", (service_id,))
    actor = g.user["id"]
    if not row or row["user_id"] >= 0:
        return actor
    from .team_services import team_service

    team, saved = team_service(service_id)
    if not read and not team["can_edit"]:
        abort(404)
    g.plan_team = team
    g.authorized_plan = (service_id, read)
    g.plan_owner = saved["user_id"]
    return g.plan_owner


# Re-evaluate grants in the same transaction as the actual write.
EDITOR_PARISH = """select p.id from parishes p join users a on a.id=? and a.deleted_at is null
    left join workspace_members m on m.parish_id=p.id and m.user_id=a.id
    where p.id=? and (p.owner_id=a.id or (m.role='editor' and m.status='accepted'))"""


def editor_batch(db, statements, owner, parish_id=None):
    if owner >= 0:
        return db.batch(statements)
    from .workspace import access
    from .infrastructure import DatabaseStatement as SQL

    actor = g.user["id"]
    if parish_id is None:
        row = db.fetch_one(
            "select parish_id from workspace_resources where resource_id=?", (owner,)
        )
        if not row:
            abort(404)
        parish_id = row["parish_id"]
        # A missing grant makes the scalar subquery null. The NOT NULL
        # constraint rolls back the entire edit, including history.
        statements = [
            SQL(
                "update workspace_resources set parish_id=("
                + EDITOR_PARISH
                + ") where resource_id=?",
                (actor, parish_id, owner),
            ),
            *statements,
        ]
    try:
        return db.batch(statements)
    except Exception:
        if not access(parish_id)["can_edit"]:
            abort(404)
        raise
