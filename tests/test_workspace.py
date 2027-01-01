from ordinarium.db import get_database_gateway
from ordinarium.workspace import access_for

HOME = "/workspaces/mark"
TEAM = HOME + "/team"
MEMBERSHIP = HOME + "/membership"
EMAIL = "editor@example.org"


def setup_parish(app, owner, member):
    with app.app_context():
        db = get_database_gateway()
        for pid, name in (("mark", "St Mark’s"), ("luke", "St Luke’s")):
            db.execute(
                "insert into parishes values(?,?,?,'America/New_York')",
                (pid, owner, name),
            )
        db.execute(
            "insert into parish_memberships values ('mark',?,'active')", (owner,)
        )
        db.execute(
            "insert into parish_memberships values ('luke',?,'active')", (member,)
        )
        db.execute(
            "insert into planning_library values(?,'documents','parish:mark','{}')",
            (owner,),
        )


def signed(app, user):
    client = app.test_client()
    with client.session_transaction() as session:
        session["_user_id"] = str(user)
        session["_fresh"] = True
    return client


def change(app, actor, action, **kwargs):
    with app.app_context():
        row = get_database_gateway().fetch_one(
            "select revision from workspace_members where parish_id='mark' and user_id=?",
            (actor,),
        )
        return dict(action=action, member_id=actor, revision=row["revision"], **kwargs)


def invite(client):
    assert (
        client.post(
            TEAM,
            data=dict(action="invite", email=EMAIL, role="editor", can_publish="on"),
        ).status_code
        == 302
    )


def test_roles_scope_and_revoke(app, auth_client, user_factory):
    owner_client, owner = auth_client
    member = user_factory(email=EMAIL)
    client = signed(app, member)
    second = signed(app, member)
    setup_parish(app, owner, member)
    assert client.get("/workspaces/luke").status_code == 404
    assert client.get(HOME).status_code == 404
    invite(owner_client)
    assert "Review invitations" in client.get("/services").text
    assert "Accept workspace invitation" in client.get("/settings").text
    assert client.get(HOME).status_code == 404
    accept = change(app, member, "accept")
    assert client.post(MEMBERSHIP, data=accept).status_code == 302
    assert second.get(HOME).status_code == 200
    assert "no-store" in second.get(HOME).headers["Cache-Control"]
    assert second.get(TEAM).status_code == 404
    assert client.post(TEAM, data=change(app, member, "offer")).status_code == 404
    assert client.get("/workspaces/luke").status_code == 404
    with app.app_context():
        db = get_database_gateway()
        role = access_for(db, "mark", member)
        assert role["can_edit"] and role["can_publish"]
        assert not role["can_approve"] and not role["can_coordinate"]
        assert (
            db.fetch_one(
                "select parish_id from parish_memberships where user_id=? and status='active'",
                (member,),
            )["parish_id"]
            == "luke"
        )
    stale = change(
        app, member, "role", role="editor", can_approve="on", can_coordinate="on"
    )
    owner_client.post(TEAM, data=stale)
    with app.app_context():
        role = access_for(get_database_gateway(), "mark", member)
        assert (
            role["can_coordinate"] and role["can_approve"] and not role["can_publish"]
        )
    owner_client.post(
        TEAM, data=change(app, member, "role", role="viewer", can_publish="on")
    )
    owner_client.post(TEAM, data=stale)
    with app.app_context():
        role = access_for(get_database_gateway(), "mark", member)
        assert role["role"] == "viewer"
        assert not any(
            role[k]
            for k in ("can_publish", "can_approve", "can_edit", "can_coordinate")
        )
    owner_client.post(TEAM, data=change(app, member, "remove"))
    assert second.get(HOME).status_code == 404
    with app.app_context():
        assert access_for(get_database_gateway(), "mark", member) is None
    invite(owner_client)
    assert client.post(MEMBERSHIP, data=accept).status_code == 404
    assert (
        client.post(MEMBERSHIP, data=change(app, member, "decline")).status_code == 302
    )


def test_owner_transfer_needs_consent_and_protects_last_owner(
    app, auth_client, user_factory
):
    first, owner = auth_client
    member = user_factory(email=EMAIL)
    client = signed(app, member)
    admin = signed(
        app, user_factory(email="admin@example.org", feature_flags={"admin": True})
    )
    setup_parish(app, owner, member)
    assert (
        first.post(MEMBERSHIP, data=dict(action="leave", revision=0)).status_code == 404
    )
    invite(first)
    client.post(MEMBERSHIP, data=change(app, member, "accept"))
    assert (
        client.post(MEMBERSHIP, data=change(app, member, "accept_transfer")).status_code
        == 404
    )
    first.post(TEAM, data=change(app, member, "offer"))
    stale = change(app, member, "accept_transfer")
    first.post(TEAM, data=change(app, member, "cancel"))
    assert client.post(MEMBERSHIP, data=stale).status_code == 404
    first.post(TEAM, data=change(app, member, "offer"))
    assert "Accept ownership" in client.get("/settings").text
    assert first.get(TEAM).status_code == 200
    assert (
        client.post(MEMBERSHIP, data=change(app, member, "accept_transfer")).status_code
        == 302
    )
    assert first.get(HOME).status_code == 404
    assert client.get(TEAM).status_code == 200
    assert admin.post(f"/admin/users/{member}/delete").status_code == 302
    other = user_factory(email="other@example.org")
    admin.post("/admin/users/bulk-delete", data=dict(user_ids=[owner, member, other]))
    with app.app_context():
        db = get_database_gateway()
        assert (
            db.fetch_one(
                "select user_id from planning_library where key='parish:mark'"
            )["user_id"]
            == member
        )
        assert access_for(db, "mark", member)["role"] == "owner"
        assert access_for(db, "luke", owner)["role"] == "owner"
        assert db.fetch_one("select deleted_at from users where id=?", (other,))[
            "deleted_at"
        ]
