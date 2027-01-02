import re
from uuid import uuid4

from ordinarium.db import get_database_gateway
from team_helpers import shared, member
from test_team_discussion import sign


PATH = "/service/911/approval"


def submission(client):
    response = client.get(PATH)
    assert response.status_code == 200
    page = response.text
    return dict(
        action="submit",
        audience="bulletin",
        for_audience="bulletin",
        section=re.findall('name="section" value="([^"]+)" checked', page),
        stamp=re.search('name="stamp" value="([^"]+)"', page)[1],
        accepted=re.findall('name="accepted" value="([^"]+)"', page),
    )


def submit(client):
    data = submission(client)
    response = client.post(PATH, data=data)
    assert response.status_code == 302, response.text[-1300:]
    return response.location


def publish(client, path, mode="fixed", **params):
    return client.post(
        path, data=dict(action="publish", mode=mode, request_id=uuid4().hex, **params)
    )


def test_solo(app, auth_client):
    client, owner = auth_client
    shared(app, owner)
    path = submit(client)
    document = path.replace("/approval/", "/documents/") + ".docx"
    assert client.get(document).status_code == 404
    assert b"Record that I approved" in client.get(path).data
    assert client.post(path, data=dict(action="approve")).status_code == 403
    assert publish(client, path).status_code == 403
    assert (
        client.post(path, data=dict(action="approve", self_approval="yes")).status_code
        == 302
    )
    assert client.get(document).data.startswith(b"PK")
    assert b"Self-approved" in client.get(path).data
    assert publish(client, path).status_code == 302
    assert publish(client, path, "continuing").status_code == 302
    with app.app_context():
        db = get_database_gateway()
        fixed = db.fetch_one(
            "select * from service_links where advancing_audience is null"
        )
        moving = db.fetch_one(
            "select * from service_links where advancing_audience is not null"
        )
        db.execute(
            "update services set service_date='2027-03-14', revision=revision+1 where id=911"
        )
    fixed_url = "/share/" + fixed["share_uuid"]
    moving_url = "/share/" + moving["share_uuid"]
    assert b"March 7, 2027" in client.get(fixed_url).data
    assert b"March 14, 2027" not in client.get(moving_url).data
    assert b"Continuing link" in client.get("/service/911/links").data
    assert (
        client.get("/service/911/links/" + fixed["id"] + "/qr.png").status_code == 200
    )
    later = submit(client)
    assert (
        client.post(later, data=dict(action="approve", self_approval="yes")).status_code
        == 302
    )
    with app.app_context():
        get_database_gateway().execute(
            "update service_links set expires_at='2001-10-01' where id=?",
            (moving["id"],),
        )
    assert (
        publish(client, later, "advance", link=moving["id"], generation=0).status_code
        == 409
    )
    with app.app_context():
        get_database_gateway().execute(
            "update service_links set expires_at=null where id=?", (moving["id"],)
        )
    assert (
        publish(client, later, "advance", link=moving["id"], generation=0).status_code
        == 302
    )
    assert b"March 14, 2027" in client.get(moving_url).data
    assert b"March 14, 2027" not in client.get(fixed_url).data
    assert (
        publish(client, path, "advance", link=moving["id"], generation=1).status_code
        == 409
    )


def test_grants_and_stale(app, auth_client, user_factory):
    client, owner = auth_client
    parish = shared(app, owner)
    approver = user_factory("approver@example.org")
    publisher = user_factory("publisher@example.org")
    viewer = user_factory("viewer@example.org")
    member(app, parish, publisher, can_publish=True)
    assert b"only approver" in client.get(PATH).data
    member(app, parish, approver, can_approve=True)
    member(app, parish, viewer, "viewer")
    path = submit(client)
    assert (
        client.post(path, data=dict(action="approve", self_approval="yes")).status_code
        == 403
    )
    with app.app_context():
        get_database_gateway().execute(
            "update services set title='Change', revision=revision+1 where id=911"
        )
    sign(client, approver)
    assert client.post(path, data=dict(action="approve")).status_code == 409
    sign(client, publisher)
    path = submit(client)
    assert client.post(path, data=dict(action="approve")).status_code == 403
    sign(client, approver)
    assert client.post(path, data=dict(action="approve")).status_code == 302
    assert publish(client, path).status_code == 403
    assert client.get("/service/911/links").status_code == 404
    sign(client, publisher)
    assert publish(client, path).status_code == 302
    assert client.get("/service/911/links").status_code == 200
    sign(client, viewer)
    assert client.get(path).status_code == 200
    assert (
        client.get(path.replace("/approval/", "/documents/") + ".docx").status_code
        == 404
    )
    assert client.post(PATH, data=dict(action="submit")).status_code == 403
    assert publish(client, path).status_code == 403
    with app.app_context():
        db = get_database_gateway()
        db.execute("delete from workspace_members where user_id=?", (viewer,))
        db.execute(
            "insert into service_shares(service_id,share_uuid) values(911,'unsafe')"
        )
    assert client.get(path).status_code == 404
    assert client.get("/share/unsafe").status_code == 404


def test_submission_order_survives_reverse_import(app, auth_client):
    from ordinarium.team_approval import stages

    client, owner = auth_client
    shared(app, owner)
    first = submit(client)
    with app.app_context():
        db = get_database_gateway()
        db.execute("update services set revision=revision+1 where id=911")
    second = submit(client)
    with app.app_context():
        db = get_database_gateway()
        rows = db.fetch_all(
            "select * from service_approvals order by submission_order desc"
        )
        db.execute("delete from service_approvals")
        for row in rows:
            db.execute(
                "insert into service_approvals values("
                + ",".join("?" for _ in row)
                + ")",
                tuple(row.values()),
            )
        history = stages(dict(id=911, revision=1))
        assert second.endswith(history[0]["edition_id"])
        assert first.endswith(history[1]["edition_id"])
