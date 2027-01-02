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


def test_no_ambiguous_invitation(app, auth_client, user_factory):
    client, owner = auth_client
    shared(app, owner)
    user_factory(email="Reader@example.org")
    user_factory(email="reader@example.org")
    client.post(
        ROOT, data=dict(action="invite", email="reader@example.org", ministry="reader")
    )
    with app.app_context():
        assert not get_database_gateway().fetch_one(
            "select 1 from ministry_assignments"
        )


def test_downgraded_coordinator_cannot_write(
    app, auth_client, user_factory, monkeypatch
):
    from ordinarium.infrastructure import SQLiteGateway

    client, owner = auth_client
    parish = shared(app, owner)
    coordinator = user_factory(email="editor@example.org")
    member(app, parish, coordinator, can_coordinate=True)
    recipient = user_factory(email="reader@example.org")
    key = assign(app, client, owner, recipient, "reader@example.org")
    switch(client, coordinator)
    note = dict(action="add", assignment=key, section="text:75", body="Private")
    assert client.post(VIEW, data=note).status_code == 302
    with app.app_context():
        note_id = get_database_gateway().fetch_one("select id from ministry_notes")[
            "id"
        ]
    operations = [
        (
            "insert into ministry_assignments",
            ROOT,
            dict(action="invite", email="reader@example.org", ministry="musician"),
        ),
        (
            "delete from ministry_assignments",
            ROOT,
            dict(action="remove", assignment=key),
        ),
        ("insert into ministry_notes", VIEW, note),
        ("delete from ministry_notes", VIEW, dict(action="delete", note=note_id)),
    ]
    original = SQLiteGateway.execute
    for prefix, path, data in operations:

        def race(db, sql, params=()):
            if sql.strip().startswith(prefix):
                original(
                    db,
                    "update workspace_members set can_coordinate=0 where user_id=?",
                    (coordinator,),
                )
            return original(db, sql, params)

        with monkeypatch.context() as patch:
            patch.setattr(SQLiteGateway, "execute", race)
            assert client.post(path, data=data).status_code == 404
        with app.app_context():
            db = get_database_gateway()
            assert db.fetch_all("select id from ministry_assignments") == [{"id": key}]
            assert db.fetch_all("select id from ministry_notes") == [{"id": note_id}]
            db.execute(
                "update workspace_members set can_coordinate=1 where user_id=?",
                (coordinator,),
            )


def test_membership_removal_ends_ministry_access(app, auth_client, user_factory):
    client, owner = auth_client
    parish = shared(app, owner)
    person = user_factory(email="shared-reader@example.org")
    member(app, parish, person, role="viewer")
    assign(app, client, owner, person, "shared-reader@example.org")
    switch(client, person)
    assert client.get(VIEW).status_code == 200
    with app.app_context():
        get_database_gateway().execute(
            "delete from workspace_members where parish_id=? and user_id=?", (parish, person)
        )
    assert client.get(VIEW).status_code == 404


def test_open_reader_detects_new_service_revision(app, auth_client, user_factory):
    client, owner = auth_client
    shared(app, owner)
    person = user_factory(email="change@example.org")
    assign(app, client, owner, person, "change@example.org")
    switch(client, person)
    stamp = re.search('data-access="([^"]+)"', client.get(VIEW).text)[1]
    with app.app_context():
        get_database_gateway().execute("update services set revision=revision+1 where id=911")
    assert client.get(VIEW + "?access=" + stamp).status_code == 409
