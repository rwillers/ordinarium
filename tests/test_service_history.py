import json
from ordinarium.db import get_db


def test_history_and_versions(app, auth_client, service_factory):
    client, owner = auth_client
    service_factory(owner, 101, service_date="2099-01-04", text_order="[68]")
    path = "/service/101"

    def edit(rev, order):
        return client.patch(
            path,
            data={"autosave": "1", "ids": order},
            headers={"X-Service-Revision": str(rev)},
        )

    def history(rev, action, **kwargs):
        return client.post(
            path + "/history", data={"revision": rev, "action": action, **kwargs}
        )

    def order():
        with app.app_context():
            return json.loads(
                get_db()
                .execute("select text_order from services where id=101")
                .fetchone()[0]
            )

    assert history(0, "name", label="Original").status_code == 302
    assert edit(0, "69").headers["X-Service-Revision"] == "1"
    assert edit(0, "70").status_code == 409
    assert edit(1, "70").status_code == 200
    assert history(2, "undo").status_code == 302
    assert order() == ["text:69"]
    assert history(3, "undo").status_code == 302
    assert order() == [68]
    assert history(4, "redo").status_code == 302
    assert order() == ["text:69"]
    assert history(5, "redo").status_code == 302
    assert order() == ["text:70"]
    with app.app_context():
        named = (
            get_db()
            .execute("select id from service_history where kind='named'")
            .fetchone()[0]
        )
    assert history(6, "restore", version_id=named).status_code == 302
    assert order() == [68]
    assert history(7, "undo").status_code == 302
    assert order() == ["text:70"]
    assert edit(7, "71").status_code == 409
    assert edit(8, "71").status_code == 200
    assert history(9, "redo").status_code == 404
    assert history(8, "undo").status_code == 409
    assert "Original" in client.get(path).text


def test_custom_undo_delete_and_recovery(
    app, auth_client, user_factory, service_factory
):
    client, owner = auth_client
    other = user_factory(email="else@example.com")
    service_factory(owner, 101, service_date="2099-01-04")
    path = "/service/101"
    edit = path + "/custom-element"
    response = client.post(
        edit, data={"title": "Notice", "text": "Original", "autosave": "1"}
    )
    custom = response.json["custom_id"]
    data = {"title": "Notice", "text": "Updated", "autosave": "1", "custom_id": custom}
    assert (
        client.post(edit, data=data, headers={"X-Service-Revision": "0"}).status_code
        == 409
    )
    assert (
        client.post(edit, data=data, headers={"X-Service-Revision": "1"}).status_code
        == 200
    )
    # The plan changed after the edit. Undo must still replace custom rows.
    with app.app_context():
        db = get_db()
        db.execute(
            "insert into service_pco_links(service_id,pco_service_type_id,pco_plan_id) values (101,'type','new-plan')"
        )
        db.commit()
    assert (
        client.post(
            path + "/history", data={"action": "undo", "revision": 2}
        ).status_code
        == 302
    )
    with app.app_context():
        db = get_db()
        assert (
            db.execute(
                "select text from service_custom_elements where id=?", (custom,)
            ).fetchone()[0]
            == "Original"
        )
        db.execute(
            "insert into service_shares(service_id,share_uuid) values(101,'old-link')"
        )
        db.commit()
    client.post(path + "/delete")
    assert client.get(path).status_code == 404
    assert "Recently deleted" in client.get("/services").text
    with app.app_context():
        entry = (
            get_db()
            .execute("select id from service_history where kind='deleted'")
            .fetchone()[0]
        )
    restore = f"/services/deleted/{entry}/restore"
    with client.session_transaction() as session:
        session["_user_id"] = str(other)
    assert client.post(restore).status_code == 404
    with client.session_transaction() as session:
        session["_user_id"] = str(owner)
    assert client.post(restore).status_code == 302
    assert client.post(restore).status_code == 404
    with app.app_context():
        db = get_db()
        assert not db.execute(
            "select * from service_shares where service_id=101"
        ).fetchone()
        assert (
            db.execute(
                "select text from service_custom_elements where id=?", (custom,)
            ).fetchone()[0]
            == "Original"
        )
    client.post("/services/bulk-delete", data={"service_ids": [101]})
    with app.app_context():
        db = get_db()
        db.execute(
            "update service_history set created_at=datetime('now','-31 days') where kind='deleted'"
        )
        db.commit()
    assert "Recently deleted (" not in client.get("/services").text


def test_copy_and_undo_preserve_latest_publication(app, auth_client, service_factory):
    import re

    client, owner = auth_client
    for sid in [101, 102]:
        service_factory(owner, sid, service_date="2099-01-04")
    with app.app_context():
        db = get_db()
        db.execute(
            "insert into service_pco_item_links(service_id,ordinarium_token,pco_item_id) values (102,'text:68','existing')"
        )
        db.commit()
    path = "/service/101/copy-elements"
    data = {"service_ids": 102}
    preview = client.post(path, data=data)
    data["revision"] = re.search(r'name="revision" value="([^"]+)"', preview.text)[1]
    assert client.post(path, data=data).status_code == 302
    with app.app_context():
        db = get_db()
        assert (
            db.execute(
                "select pco_item_id from service_pco_item_links where service_id=102"
            ).fetchone()[0]
            == "existing"
        )
        assert "links" not in json.loads(
            db.execute(
                "select snapshot from service_history where service_id=102"
            ).fetchone()[0]
        )
        db.execute(
            "update service_pco_item_links set pco_item_id='latest' where service_id=102"
        )
        db.commit()
    assert (
        client.post(
            "/service/102/history", data={"action": "undo", "revision": 1}
        ).status_code
        == 302
    )
    with app.app_context():
        assert (
            get_db()
            .execute(
                "select pco_item_id from service_pco_item_links where service_id=102"
            )
            .fetchone()[0]
            == "latest"
        )


def test_inline_history_returns_rendered_rows_and_revision(
    auth_client, service_factory
):
    client, owner = auth_client
    service_factory(owner, 101, service_date="2099-01-04", text_order="[68]")
    path = "/service/101"
    created = client.post(
        path + "/custom-element",
        data={"title": "Notice <test>", "text": "Original", "autosave": "1"},
    )
    custom = created.json["custom_id"]

    def step(action, revision):
        return client.post(
            path + "/history",
            data={"action": action, "revision": revision},
            headers={"Accept": "application/json", "X-Service-Revision": str(revision)},
        )

    undo = step("undo", 1)
    assert undo.status_code == 200
    assert undo.headers["X-Service-Revision"] == "2"
    assert undo.json["has_redo"] and not undo.json["has_undo"]
    assert 'data-custom-id="' + str(custom) + '"' not in undo.json["rows"]
    assert "<tr" in undo.json["rows"] and "<script" not in undo.json["rows"]
    assert step("redo", 1).status_code == 409
    redo = step("redo", 2)
    assert redo.headers["X-Service-Revision"] == "3"
    assert redo.json["has_undo"] and not redo.json["has_redo"]
    assert "Notice &lt;test&gt;" in redo.json["rows"]
    assert "Change redone" not in client.get(path).text


def test_concurrent_recovery_preserves_elements(
    app, auth_client, service_factory, monkeypatch
):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from ordinarium.infrastructure import SQLiteGateway

    client, owner = auth_client
    service_factory(owner, 101, service_date="2099-01-04", text_order="[68]")
    response = client.post(
        "/service/101/custom-element",
        data={"title": "Notices", "text": "Keep", "autosave": "1"},
    )
    custom = response.json["custom_id"]
    with app.app_context():
        db = get_db()
        db.execute(
            "insert into service_shares(service_id,share_uuid) values(101,'old')"
        )
        db.execute(
            "insert into service_pco_links(service_id,pco_service_type_id,pco_plan_id) values(101,'type','old')"
        )
        db.commit()
        order, revision = db.execute(
            "select text_order,revision from services where id=101"
        ).fetchone()
    assert client.post("/service/101/delete").status_code == 302
    with app.app_context():
        entry = (
            get_db()
            .execute("select id from service_history where kind='deleted'")
            .fetchone()[0]
        )

    original = SQLiteGateway.batch
    ready = Barrier(2, timeout=10)

    def synchronize(self, statements):
        ready.wait()
        return original(self, statements)

    monkeypatch.setattr(SQLiteGateway, "batch", synchronize)

    def restore(_):
        editor = app.test_client()
        with editor.session_transaction() as session:
            session["_user_id"] = str(owner)
            session["_fresh"] = True
        return editor.post(f"/services/deleted/{entry}/restore").status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(restore, range(2))) == [302, 404]
    with app.app_context():
        db = get_db()
        assert tuple(
            db.execute(
                "select text_order,revision from services where id=101"
            ).fetchone()
        ) == (order, revision + 1)
        assert [
            tuple(row)
            for row in db.execute(
                "select id,title,text from service_custom_elements where service_id=101"
            )
        ] == [(custom, "Notices", "Keep")]
        for table in ("service_shares", "service_pco_links"):
            assert not db.execute(
                f"select 1 from {table} where service_id=101"
            ).fetchone()
