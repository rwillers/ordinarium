import re
import io
from docx import Document
from team_helpers import shared, member
from ordinarium.db import get_database_gateway

ROOT = "/team/services/911/ministry"
VIEW = "/ministry/911/reader"


def switch(client, actor):
    with client.session_transaction() as session:
        session["_user_id"] = str(actor)


def assign(app, client, owner, actor, email, ministry="reader"):
    switch(client, owner)
    assert (
        client.post(
            ROOT, data=dict(action="invite", email=email, ministry=ministry)
        ).status_code
        == 302
    )
    with app.app_context():
        key = get_database_gateway().fetch_one(
            "select id from ministry_assignments where service_id=911 and user_id=? and ministry=?",
            (actor, ministry),
        )["id"]
    switch(client, actor)
    assert client.get(f"/ministry/911/{ministry}").status_code == 404
    assert (
        client.post(
            "/ministry/invitations/" + key, data=dict(status="accepted")
        ).status_code
        == 302
    )
    switch(client, owner)
    return key


def test_private_ministry(app, auth_client, user_factory):
    client, owner = auth_client
    parish = shared(app, owner)
    a = user_factory(email="one@example.org")
    b = user_factory(email="two@example.org")
    member(app, parish, b, can_coordinate=True)
    key = assign(app, client, owner, a, "one@example.org")
    sentinel = "Private sentinel 4039"
    assert (
        client.post(
            VIEW,
            data=dict(action="add", section="text:75", assignment=key, body=sentinel),
        ).status_code
        == 302
    )
    assert sentinel in client.get(VIEW).text
    switch(client, b)
    assert sentinel not in client.get(VIEW).text
    switch(client, a)
    page = client.get(VIEW)
    assert sentinel in page.text and page.cache_control.no_store
    assert (
        "Thanks be to God" in page.text
        and "The Prayer of Consecration" not in page.text
    )
    stamp = re.search('data-access="([^"]+)"', page.text)[1]
    assert client.get(VIEW + "?access=" + stamp).status_code == 204
    assert client.get("/ministry/911/clergy").status_code == 404
    assert (
        client.post(
            VIEW, data=dict(action="add", assignment=key, section="text:75", body="bad")
        ).status_code
        == 404
    )
    assert (
        client.post(ROOT, data=dict(action="remove", assignment=key)).status_code == 404
    )
    switch(client, owner)
    with app.app_context():
        db = get_database_gateway()
        assert sentinel not in str(db.fetch_one("select * from services where id=911"))
    assert (
        client.post(ROOT, data=dict(action="remove", assignment=key)).status_code == 302
    )
    switch(client, a)
    assert client.get(VIEW + "?access=" + stamp).status_code == 404
    assert client.get(VIEW).status_code == 404


def test_note_not_in_outputs(app, auth_client, user_factory):
    from ordinarium.editions import resolve_edition, frozen_payload
    from ordinarium.text_export import (
        format_document,
        render_text_export_html,
        render_docx_bytes,
    )
    from ordinarium.pco_sync import _load_service_plan

    client, owner = auth_client
    shared(app, owner)
    a = user_factory(email="one@example.org")
    key = assign(app, client, owner, a, "one@example.org")
    secret = "Sensitive private message"
    client.post(
        VIEW, data=dict(action="add", section="text:75", assignment=key, body=secret)
    )
    with app.test_request_context():
        app.preprocess_request()
        for destination in ("share", "pdf", "word", "offline"):
            edition = resolve_edition(911, -911, destination)
            assert secret not in str(frozen_payload(edition))
            context = format_document(edition["context"], 911)
            assert secret not in render_text_export_html(context)
            assert secret not in "".join(
                p.text
                for p in Document(io.BytesIO(render_docx_bytes(context))).paragraphs
            )
        assert secret not in str(_load_service_plan(911, -911))
