import json
from team_helpers import shared, member
from test_team_ministry import assign, switch
from ordinarium.db import get_database_gateway
from ordinarium.team_music import with_music, music_items

URL = "/team/services/911/music"
VIEW = "/ministry/911/musician"


def music_form(revision, **kwargs):
    data = dict(
        action="add",
        title="Evening Song",
        number="122",
        tune="Spring",
        credit="Test credit",
        placement="after",
        section="text:75",
        revision=revision,
        bulletin="yes",
        musician="yes",
    )
    data.update(kwargs)
    return data


def test_music(app, auth_client, user_factory):
    client, owner = auth_client
    parish = shared(app, owner)
    musician = user_factory(email="player@example.org")
    viewer = user_factory(email="viewer@example.org")
    member(app, parish, viewer, "viewer")
    key = assign(app, client, owner, musician, "player@example.org", "musician")
    with app.app_context():
        revision = get_database_gateway().fetch_one(
            "select revision from services where id=911"
        )["revision"]
    switch(client, viewer)
    assert client.post(URL, data=music_form(revision)).status_code == 404
    switch(client, owner)
    assert client.post(URL, data=music_form(revision)).status_code == 302
    assert client.post(URL, data=music_form(revision)).status_code == 409
    with app.app_context():
        db = get_database_gateway()
        item = music_items(911)[0]
        service = db.fetch_one("select * from services where id=911")
        assert service["revision"] == revision + 1
        assert (
            db.fetch_one("select count(*) n from service_history where service_id=911")[
                "n"
            ]
            == 1
        )
    cue = dict(
        action="cue", music=item["id"], assignment=key, cue="Private cue sentinel"
    )
    assert client.post(URL, data=cue).status_code == 302
    switch(client, musician)
    assert client.post(URL, data=cue).status_code == 404
    result = client.get(VIEW).text
    assert "Private cue sentinel" in result and "Evening Song" in result
    switch(client, owner)
    with app.app_context():
        first = dict(token="text:75", title="Reading", text="")
        second = dict(token="text:76", title="Reading", text="")
        sections = [dict(key=t["token"], disabled=False) for t in [first, second]]
        ctx = dict(ordinaries=[second, first])
        frozen = with_music(service, sections, ctx, "bulletin")
        assert [r["title"] for r in frozen["ordinaries"]] == [
            "Reading",
            "Reading",
            "122 · Evening Song",
        ]
        assert "Private cue" not in json.dumps(frozen)
        assert "Test credit" in json.dumps(frozen)
        assert with_music(service, sections, ctx, "celebrant") == ctx
        assert with_music(
            service, sections, dict(ordinaries=[second]), "bulletin"
        ) == dict(ordinaries=[second])
        sections[0]["disabled"] = True
        assert with_music(service, sections, ctx, "musician") == ctx
    assert (
        client.post(
            URL,
            data=music_form(
                revision + 1,
                action="edit",
                title="Changed",
                music=item["id"],
                bulletin="",
            ),
        ).status_code
        == 302
    )
    with app.app_context():
        sections[0]["disabled"] = False
        assert with_music(service, sections, ctx, "bulletin") == ctx
        assert "Evening Song" in json.dumps(frozen)
        assert "Changed" in json.dumps(with_music(service, sections, ctx, "musician"))
    assert (
        client.post(
            URL, data=dict(action="remove", music=item["id"], revision=revision + 2)
        ).status_code
        == 302
    )
    assert "Private cue sentinel" not in client.get(VIEW).text


def test_submission_music_revision(app, auth_client):
    from test_team_approval import submit

    client, owner = auth_client
    shared(app, owner)
    path = submit(client)
    with app.app_context():
        revision = get_database_gateway().fetch_one(
            "select revision from services where id=911"
        )["revision"]
    assert client.post(URL, data=music_form(revision)).status_code == 302
    assert (
        client.post(path, data=dict(action="approve", self_approval="yes")).status_code
        == 409
    )
    current = submit(client)
    assert "Evening Song" in client.get(current).text
    assert (
        client.post(
            current, data=dict(action="approve", self_approval="yes")
        ).status_code
        == 302
    )
    with app.app_context():
        music = music_items(911)[0]
    assert (
        client.post(
            URL,
            data=music_form(
                revision + 1, action="edit", music=music["id"], title="New title"
            ),
        ).status_code
        == 302
    )
    assert (
        "Evening Song" in client.get(current).text
        and "New title" not in client.get(current).text
    )


def test_music_recovery_and_document_preview(app, auth_client):
    client, owner = auth_client
    shared(app, owner)
    assert client.post(URL, data=music_form(0)).status_code == 302
    for revision, action, count in [(1, "undo", 0), (2, "redo", 1)]:
        assert (
            client.post(
                "/service/911/history", data=dict(revision=revision, action=action)
            ).status_code
            == 302
        )
        with app.app_context():
            assert len(music_items(911)) == count
    preview = client.post(
        "/service/911/documents",
        data=dict(audience="bulletin", format="pdf", action="preview"),
    )
    assert preview.status_code == 200
    assert preview.text.count("Evening Song") == 1
