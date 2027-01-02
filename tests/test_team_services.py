import re
from ordinarium.db import get_db
from team_helpers import shared, member
from test_workspace import signed


def test_scope_and_stale_tab(app, auth_client, user_factory):
    client, owner = auth_client
    pid = shared(app, owner)
    editor = user_factory(email="editor2@example.com")
    reader = user_factory(email="reader2@example.com")
    outsider = user_factory(email="other2@example.com")
    shared(app, outsider, 912)
    member(app, pid, editor)
    member(app, pid, reader, role="viewer")
    base = "/service/911"
    other = signed(app, outsider)
    viewer = signed(app, reader)
    writer = signed(app, editor)
    for path in ("", "/team", "/view", "/documents", "/edit-liturgy", "/review"):
        assert other.get(base + path).status_code == 404
        assert writer.get(base + path).status_code == 200
        assert viewer.get(base + path).status_code == (
            200 if path in ("/team", "/view") else 404
        )
    assert writer.get(base + "/publish").status_code == 404
    assert writer.post(base + "/share").status_code != 200
    assert viewer.patch(base, data={"title": "No"}).status_code == 404
    assert (
        writer.patch(
            base,
            data=dict(title="Yes", autosave=1),
            headers={"X-Service-Revision": "0"},
        ).status_code
        == 200
    )
    assert (
        client.patch(
            base,
            data=dict(title="Lost", autosave=1),
            headers={"X-Service-Revision": "0"},
        ).status_code
        == 409
    )
    assert writer.post(base + "/offline").json["account"] == str(editor)
    with app.app_context():
        db = get_db()
        db.execute("delete from workspace_members where user_id=?", (editor,))
        db.commit()
    assert writer.get(base + "/team").status_code == 404
    assert writer.post(base + "/offline").status_code == 404
    assert (
        writer.patch(
            base, data=dict(title="No", autosave=1), headers={"X-Service-Revision": "1"}
        ).status_code
        == 404
    )


def test_copy_and_library(app, auth_client, service_factory, user_factory):
    client, owner = auth_client
    pid = shared(app, owner)
    service_factory(owner, 725, title="Original", service_date="2027-03-07")
    start = "/workspaces/" + pid
    with app.app_context():
        db = get_db()
        db.execute(
            "insert into service_custom_templates(id,user_id,title,text) values(711,?,'Hymn','Verse')",
            (owner,),
        )
        db.execute(
            "update services set planning_metadata=? where id=725",
            ('{"pco_plan_template_id":"secret"}',),
        )
        db.commit()
    for source in ["element:711", "service:725"]:
        data = {"source": source, "name": "Opening hymn"}
        preview = client.post(start + "/copy", data=data)
        stamp = re.search('name="stamp" value="([^"]+)"', preview.text)[1]
        response = client.post(
            start + "/copy", data=dict(data, confirm="yes", stamp=stamp)
        )
        assert response.status_code == 302
    assert "Opening hymn" in client.get(response.location).text
    with app.app_context():
        row = (
            get_db()
            .execute("select * from services where title='Original' and user_id<0")
            .fetchone()
        )
        assert "secret" not in row["planning_metadata"]
        assert (
            get_db().execute("select user_id from services where id=725").fetchone()[0]
            == owner
        )
    assert client.get(start + "/new").status_code == 200
    assert (
        client.post(
            start + "/new",
            data=dict(start="rite:Renewed Ancient Text", title="A new plan"),
        ).status_code
        == 302
    )


def test_revocation_between_check_and_batch(
    app, auth_client, user_factory, monkeypatch
):
    from ordinarium.infrastructure import SQLiteGateway

    pid = shared(app, auth_client[1])
    editor = user_factory(email="removed@example.com")
    member(app, pid, editor)
    writer = signed(app, editor)
    original = SQLiteGateway.batch

    def remove_first(db, statements):
        db.execute("delete from workspace_members where user_id=?", (editor,))
        return original(db, statements)

    monkeypatch.setattr(SQLiteGateway, "batch", remove_first)
    assert (
        writer.patch(
            "/service/911",
            data=dict(title="Lost", autosave=1),
            headers={"X-Service-Revision": "0"},
        ).status_code
        == 404
    )
    with app.app_context():
        assert (
            get_db().execute("select revision from services where id=911").fetchone()[0]
            == 0
        )


def test_wording_undo_and_redo(app, auth_client):
    import json
    from ordinarium.text_overrides import canonical_text_hash

    client, owner = auth_client
    pid = shared(app, owner)
    with app.app_context():
        db = get_db()
        text = db.execute("select text from texts where id=70").fetchone()[0]
        payload = dict(
            text_id=70,
            replacement_text="Local wording",
            base_text_hash=canonical_text_hash(text),
        )
        db.execute(
            "insert into workspace_library values('word',?,'wording','Parish',?)",
            (pid, json.dumps(payload)),
        )
        db.commit()
    assert (
        client.post("/service/911/wording/word", data=dict(revision=0)).status_code
        == 302
    )
    for revision, action, expected in [(1, "undo", 0), (2, "redo", 1)]:
        res = client.post(
            "/service/911/history", data=dict(revision=revision, action=action)
        )
        assert res.status_code == 302
        with app.app_context():
            assert (
                get_db()
                .execute("select count(*) from user_text_overrides where user_id=-911")
                .fetchone()[0]
                == expected
            )


def test_team_new_resolves_calendar_with_or_without_a_template(app, auth_client):
    import json
    from datetime import date
    from ordinarium.liturgical_calendar import resolve_observance

    client, owner = auth_client
    pid = shared(app, owner)
    path = f"/workspaces/{pid}/new"
    rite = "Renewed Ancient Text"
    with app.app_context():
        db = get_db()
        observance = resolve_observance(date(2027, 3, 7))
        template = dict(
            service={"rite": rite},
            order_tokens=[],
            disabled_tokens=[],
            custom_rows=[],
            service_option_values={},
        )
        db.execute(
            "insert into workspace_library values ('lenten',?,'template','Lent',?)",
            (pid, json.dumps(template)),
        )
        db.commit()
    for start, day, title in (
        ("rite:" + rite, "2027-03-07", ""),
        ("template:lenten", "2027-03-07", "Choir service"),
        ("rite:" + rite, "", ""),
    ):
        result = client.post(path, data=dict(start=start, day=day, title=title))
        assert result.status_code == 302
        sid = int(result.location.rsplit("/", 1)[1])
        with app.app_context():
            row = (
                get_db()
                .execute(
                    "select season,observance_handle,title from services where id=?",
                    (sid,),
                )
                .fetchone()
            )
            if not day:
                assert tuple(row) == (None, None, None)
            else:
                assert tuple(row) == (
                    "Lent",
                    observance.handle,
                    title or observance.name,
                )
