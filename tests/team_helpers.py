"""Local parish fixtures. No remote accounts or external services."""

from ordinarium.db import get_db


def shared(app, owner, service_id=911):
    parish_id = f"parish-{owner}"
    with app.app_context():
        db = get_db()
        db.execute(
            "insert or ignore into parishes values(?,?,?,?)",
            (parish_id, owner, "St Mark’s", "America/New_York"),
        )
        db.execute(
            "insert into users(id,email,deleted_at) values(?,?,CURRENT_TIMESTAMP)",
            (-service_id, f"workspace-{service_id}@example.invalid"),
        )
        db.execute(
            "insert into workspace_resources values(?,?)", (-service_id, parish_id)
        )
        db.execute(
            "insert into services(id,user_id,title,rite,service_date) values(?,?,'Sunday Eucharist','Renewed Ancient Text','2027-03-07')",
            (service_id, -service_id),
        )
        db.commit()
    return parish_id


def member(app, parish_id, user_id, role="editor", **grants):
    with app.app_context():
        db = get_db()
        db.execute(
            """insert into workspace_members(parish_id,user_id,role,status,can_approve,can_publish,can_coordinate)
            values(?,?,?,'accepted',?,?,?)""",
            (
                parish_id,
                user_id,
                role,
                *(
                    int(grants.get(k, False))
                    for k in ("can_approve", "can_publish", "can_coordinate")
                ),
            ),
        )
        db.commit()
