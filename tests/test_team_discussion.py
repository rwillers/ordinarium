from uuid import uuid4
from flask import g
from ordinarium.db import get_database_gateway
from ordinarium.team_services import occurrences
from ordinarium.team_discussion import discussion_context, team_alerts
from ordinarium.service_history import checkpoint
from team_helpers import shared, member


def sign(client, actor):
    with client.session_transaction() as session:
        session["_user_id"] = str(actor)
        session["_fresh"] = True


def test_discussions(app, auth_client, user_factory):
    client, owner = auth_client
    viewer = user_factory("reader@example.org")
    other = user_factory("other@example.org")
    parish = shared(app, owner)
    member(app, parish, viewer, "viewer")
    with app.test_request_context():
        db = get_database_gateway()
        service = db.fetch_one("select * from services where id=911")
        sections = occurrences(service)
        g.user = {"id": owner}
        db.batch(checkpoint(-911, 911, service["revision"], "Edit"))
        assert db.fetch_one("select actor_id from service_history")["actor_id"] == owner
    path = "/service/911/discussion?section=" + sections[0]["key"]
    reviewers = "/service/911/reviewers"
    first = dict(
        action="comment",
        revision=service["revision"],
        body="<private>",
        request_id=uuid4().hex,
        mention=viewer,
    )
    assert client.post(path, data=first).status_code == 303
    assert client.post(path, data=first).status_code == 303
    assert b"&lt;private&gt;" in client.get(path).data
    assert (
        b"&lt;private&gt;"
        not in client.get("/service/911/discussion?section=" + sections[1]["key"]).data
    )
    reply = dict(action="comment", body="second", request_id=uuid4().hex)
    sign(client, other)
    assert client.get(path).status_code == 404
    sign(client, viewer)
    assert client.post(path, data=reply).status_code == 403
    sign(client, owner)
    assert (
        client.post(reviewers, data=dict(action="invite", member=viewer)).status_code
        == 302
    )
    sign(client, viewer)
    with app.test_request_context():
        g.user = {"id": viewer}
        notices = team_alerts()
        assert [i["kind"] for i in notices] == ["review", "mention"]
        assert "private" not in str(notices)
        db = get_database_gateway()
        db.execute("update services set revision=revision+1 where id=911")
        latest = db.fetch_one("select id from service_comments")["id"]
    assert client.post(path, data=reply).status_code == 303
    assert (
        client.post(path, data=dict(action="resolve", latest=latest)).status_code == 403
    )
    sign(client, owner)
    assert (
        client.post(path, data=dict(action="resolve", latest=latest)).status_code == 409
    )
    with app.test_request_context():
        db = get_database_gateway()
        g.user = {"id": owner}
        assert team_alerts()[0]["kind"] == "reply"
        removed = discussion_context({"id": parish, "can_edit": True}, service, [])
        assert removed["removed"][0]["total"] == 2
        latest = db.fetch_one("select max(id) as id from service_comments")["id"]
    assert (
        client.post(path, data=dict(action="resolve", latest=latest)).status_code == 303
    )
    assert client.post(path, data=reply).status_code == 409
    assert (
        client.post(path, data=dict(action="reopen", latest=latest)).status_code == 303
    )
    sign(client, viewer)
    with app.app_context():
        get_database_gateway().execute(
            "delete from workspace_members where user_id=?", (viewer,)
        )
    assert client.get(path).status_code == 404
    member(app, parish, viewer, "viewer")
    assert client.post(path, data=reply).status_code == 403
    with app.test_request_context():
        g.user = {"id": viewer}
        assert not team_alerts()


def test_reviewer_permission_ends_on_role_change_and_transfer(
    app, auth_client, user_factory
):
    from ordinarium.workspace import _transfer

    client, owner = auth_client
    viewer = user_factory("future-owner@example.org")
    parish = shared(app, owner)
    member(app, parish, viewer, "viewer")
    path = "/service/911/reviewers"
    invite = dict(action="invite", member=viewer)
    assert client.post(path, data=invite).status_code == 302
    with app.app_context():
        db = get_database_gateway()
        for user in (owner, viewer):
            db.execute(
                "insert into team_alerts(service_id,user_id,kind) values(911,?,'mention')",
                (user,),
            )
        for role in ("editor", "viewer"):
            db.execute(
                "update workspace_members set role=? where user_id=?", (role, viewer)
            )
        assert not db.fetch_one("select 1 from service_reviewers")
        assert not db.fetch_one("select 1 from team_alerts where kind='review'")
    assert client.post(path, data=invite).status_code == 302
    with app.app_context():
        db = get_database_gateway()
        db.execute(
            "update workspace_members set transfer_pending=1 where user_id=?", (viewer,)
        )
        assert _transfer(db, parish, viewer, 0)
        assert not db.fetch_one("select 1 from service_reviewers")
        assert db.fetch_all("select user_id,kind from team_alerts") == [
            dict(user_id=viewer, kind="mention")
        ]


def test_stale_editor_cannot_remove_reviewer(
    app, auth_client, user_factory, monkeypatch
):
    from ordinarium.infrastructure import SQLiteGateway

    client, owner = auth_client
    viewer = user_factory("reader@example.org")
    editor = user_factory("editor@example.org")
    parish = shared(app, owner)
    member(app, parish, viewer, "viewer")
    member(app, parish, editor)
    path = "/service/911/reviewers"
    assert (
        client.post(path, data=dict(action="invite", member=viewer)).status_code == 302
    )
    sign(client, editor)
    original = SQLiteGateway.execute

    def race(db, sql, params=()):
        if sql.startswith("delete from service_reviewers"):
            original(
                db,
                "update workspace_members set role='viewer' where user_id=?",
                (editor,),
            )
        return original(db, sql, params)

    with monkeypatch.context() as patch:
        patch.setattr(SQLiteGateway, "execute", race)
        assert (
            client.post(path, data=dict(action="remove", member=viewer)).status_code
            == 409
        )
    with app.app_context():
        db = get_database_gateway()
        assert db.fetch_one("select 1 from service_reviewers")
        assert db.fetch_one("select 1 from team_alerts where kind='review'")
    sign(client, owner)
    assert (
        client.post(path, data=dict(action="remove", member=viewer)).status_code == 302
    )
    with app.app_context():
        assert not get_database_gateway().fetch_one(
            "select 1 from team_alerts where kind='review'"
        )


def test_reply_racing_section_removal_preserves_thread_without_alert(
    app, auth_client, user_factory, monkeypatch
):
    from ordinarium import team_discussion

    client, owner = auth_client
    editor = user_factory("editor@example.org")
    member(app, shared(app, owner), editor)
    with app.app_context():
        db = get_database_gateway()
        db.execute(
            """insert into service_custom_elements(id,service_id,user_id,title,text)
            values(912,911,-911,'Hymn','Sing together')"""
        )
        revision = db.fetch_one("select revision from services where id=911")[
            "revision"
        ]
    path = "/service/911/discussion?section=custom:912"
    assert (
        client.post(
            path,
            data=dict(
                action="comment",
                body="Opening question",
                request_id=uuid4().hex,
                revision=revision,
            ),
        ).status_code
        == 303
    )

    def remove_after_lookup(service):
        rows = occurrences(service)
        assert any(row["key"] == "custom:912" for row in rows)
        db = get_database_gateway()
        db.execute("delete from service_custom_elements where id=912")
        db.execute("update services set revision=revision+1 where id=911")
        return rows

    sign(client, editor)
    with monkeypatch.context() as patch:
        patch.setattr(team_discussion, "occurrences", remove_after_lookup)
        response = client.post(
            path,
            data=dict(
                action="comment",
                body="Late answer",
                request_id=uuid4().hex,
                mention=owner,
            ),
            headers={"X-Discussion": "1"},
        )
    assert response.status_code == 409
    assert "Copy your draft" in response.json["error"]
    page = client.get(path).text
    assert (
        "Section removed" in page
        and "Opening question" in page
        and "Late answer" not in page
    )
    with app.app_context():
        assert not get_database_gateway().fetch_one(
            "select id from team_alerts where service_id=911"
        )
