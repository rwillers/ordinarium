import uuid
import segno

from ordinarium.db import get_database_gateway
from test_publication import PATH, form

LINK = "/service/810/links"
SHARE = "/service/810/share"
PASSWORD = "orchid council"


def links(app):
    with app.app_context():
        return get_database_gateway().fetch_all(
            "select * from service_links where service_id=810 and revoked_at is null"
        )


def controls(link, action="update", **kwargs):
    return dict(
        action=action,
        id=link["id"],
        token=link["share_uuid"],
        generation=link["generation"],
        zone="UTC",
        **kwargs,
    )


def legacy(client):
    return dict(
        id="legacy", share_uuid=client.post(SHARE).json["share_uuid"], generation=0
    )


def test_password_rotation_and_expiry(
    app, auth_client, service_factory, user_factory, monkeypatch
):
    client, owner = auth_client
    service_factory(owner, 810, service_date="2027-03-07")
    service_factory(
        user_factory(email="different@example.org"), 811, service_date="2027-03-07"
    )
    old = legacy(client)
    url = "/share/" + old["share_uuid"]
    reader = app.test_client()
    assert "The Holy Eucharist" in reader.get(url).text
    data = controls(
        old, password=PASSWORD, label="Choir rehearsal", expires_at="2099-02-03T12:00"
    )
    assert client.post("/service/811/links", data=data).status_code == 404
    assert client.post(LINK, data=data).status_code == 302
    assert client.post(LINK, data=data).status_code == 409
    (link,) = links(app)
    with app.app_context():
        assert not get_database_gateway().fetch_one(
            "select 1 from service_shares where service_id=810"
        )
    assert legacy(client) == old
    assert PASSWORD not in str(link)
    assert PASSWORD not in client.get(LINK).text
    assert "Choir rehearsal" in client.get(PATH).text
    locked = reader.get(url)
    assert "Link password" in locked.text and "The Holy Eucharist" not in locked.text
    assert "no-store" in locked.headers["Cache-Control"]
    assert reader.post(url, data=dict(password=PASSWORD)).status_code == 303
    assert "The Holy Eucharist" in reader.get(url).text
    qr = LINK + "/" + link["id"] + "/qr.png"
    generator = segno.make_qr
    encoded = []

    def capture(content, **kwargs):
        encoded.append(content)
        return generator(content, **kwargs)

    monkeypatch.setattr(segno, "make_qr", capture)
    assert client.get(qr.replace("/810/", "/811/")).status_code == 404
    assert client.get(qr).data.startswith(b"\x89PNG")
    assert encoded == [client.post(SHARE).json["share_url"]]
    assert client.post(LINK, data=controls(link, "rotate")).status_code == 400
    assert (
        client.post(LINK, data=controls(link, "rotate", confirm="on")).status_code
        == 302
    )
    assert reader.get(url).status_code == 404
    (new,) = links(app)
    url = "/share/" + new["share_uuid"]
    assert "Link password" in reader.get(url).text
    assert (
        client.post(LINK, data=controls(new, remove_password="on")).status_code == 302
    )
    assert "The Holy Eucharist" in reader.get(url).text
    (new,) = links(app)
    assert new["expires_at"] == "2099-02-03 12:00:00"
    with app.app_context():
        get_database_gateway().execute(
            "update service_links set expires_at=CURRENT_TIMESTAMP where service_id=810"
        )
    assert reader.get(url).status_code == client.get(qr).status_code == 404
    assert client.post(SHARE).status_code == 409
    assert client.post(LINK, data=controls(new, expires_at="")).status_code == 302
    assert reader.get(url).status_code == 200


def test_fixed_independent_links_and_unlock_limit(app, auth_client, service_factory):
    client, owner = auth_client
    service_factory(owner, 810, service_date="2027-03-07")
    assert client.post(PATH, data=form(client.get(PATH))).status_code == 302
    (original,) = links(app)
    assert (
        client.post(LINK, data=controls(original, password=PASSWORD)).status_code == 302
    )
    (original,) = links(app)
    duplicate = controls(original, "duplicate", request_id=uuid.uuid4().hex)
    assert client.post(LINK, data=duplicate).status_code == 302
    assert client.post(LINK, data=duplicate).status_code == 409
    (sibling,) = [item for item in links(app) if item["id"] != original["id"]]
    assert original["edition_id"] == sibling["edition_id"]
    reader = app.test_client()
    first = "/share/" + original["share_uuid"]
    second = "/share/" + sibling["share_uuid"]
    assert reader.post(second, data=dict(password=PASSWORD)).status_code == 303
    assert "Link password" in reader.get(first).text
    for _ in range(10):
        assert reader.post(first, data=dict(password="")).status_code == 403
    assert reader.post(first, data=dict(password=PASSWORD)).status_code == 429
    assert (
        client.post(LINK, data=controls(original, "revoke", confirm="on")).status_code
        == 302
    )
    assert reader.get(first).status_code == 404
    assert "Fixed version" in reader.get(second).text
    assert client.post("/service/810/delete").status_code == 302
    assert reader.get(second).status_code == 404
    assert not links(app)
    with app.app_context():
        entry = get_database_gateway().fetch_one(
            "select id from service_history where kind='deleted'"
        )["id"]
    assert client.post(f"/services/deleted/{entry}/restore").status_code == 302
    assert reader.get(first).status_code == reader.get(second).status_code == 404


def test_link_expiry_in_service_zone(app, auth_client, service_factory):
    client, owner = auth_client
    service_factory(owner, 810, service_date="2027-03-07")
    old = legacy(client)
    with app.app_context():
        get_database_gateway().execute(
            """update services set planning_metadata='{"zone":"America/New_York"}' where id=810"""
        )
    data = controls(old, expires_at="2099-11-01T01:30")
    assert client.post(LINK, data=data).status_code == 409
    data["zone"] = "America/New_York"
    ambiguous = client.post(LINK, data=dict(data, password=PASSWORD))
    assert "Re-enter the password" in ambiguous.text and PASSWORD not in ambiguous.text
    assert ambiguous.status_code == 400 and 'name="fold"' in ambiguous.text
    assert client.post(LINK, data=dict(data, fold="1")).status_code == 302
    (item,) = links(app)
    assert item["expires_at"] == "2099-11-01 06:30:00"


def test_simultaneous_duplicate_requests_create_one_sibling(
    app, auth_client, service_factory, monkeypatch
):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from ordinarium.infrastructure import SQLiteGateway

    client, owner = auth_client
    service_factory(owner, 810, service_date="2027-03-07")
    original = legacy(client)
    assert (
        client.post(LINK, data=controls(original, label="Original")).status_code == 302
    )
    (link,) = links(app)
    payload = controls(link, "duplicate", request_id=uuid.uuid4().hex)
    ready = Barrier(2, timeout=15)
    batch = SQLiteGateway.batch

    def synchronized(db, statements):
        ready.wait()
        return batch(db, statements)

    monkeypatch.setattr(SQLiteGateway, "batch", synchronized)

    def create(_):
        editor = app.test_client()
        with editor.session_transaction() as session:
            session["_user_id"] = str(owner)
            session["_fresh"] = True
        return editor.post(LINK, data=payload).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(create, range(2))) == [302, 409]
    assert len({item["share_uuid"] for item in links(app)}) == 2
