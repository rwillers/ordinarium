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
