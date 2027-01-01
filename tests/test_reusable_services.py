import pytest
import json
import re

from ordinarium.db import get_db


def revision(response):
    assert response.status_code == 200
    return re.search(r'name="revision" value="([^"]+)"', response.text)[1]


def test_selective_review_preserves_date_choices_and_checks_revision(
    app, auth_client, service_factory
):
    client, owner = auth_client
    service_factory(
        owner,
        101,
        service_date="2099-01-04",
        lesson_overrides={"gospel": "John 1"},
        text_order="[68,69]",
    )
    service_factory(
        owner,
        102,
        service_date="2099-01-11",
        lesson_overrides={"gospel": "Mark 2"},
        text_order="[69,68]",
    )
    path = "/service/101/copy-elements"
    with app.app_context():
        db = get_db()
        db.execute(
            "update services set proper_overrides=?,offertory_sentence_id=48 where id=102",
            (json.dumps({"collect_of_the_day": 1}),),
        )
        db.execute(
            "insert into service_custom_elements(service_id,user_id,title,text) values (102,?,'Parish notices','Keep me')",
            (owner,),
        )
        db.commit()
    data = {"service_ids": "102"}
    preview = client.post(path, data=data)
    assert "Parish notices" in preview.text
    data["revision"] = revision(preview)
    with app.app_context():
        db = get_db()
        assert (
            db.execute("select text_order from services where id=102").fetchone()[0]
            == "[69,68]"
        )
        db.execute("update services set title='Changed' where id=102")
        db.commit()
    changed = client.post(path, data=data)
    assert "changed since" in changed.text
    data["revision"] = revision(changed)
    assert client.post(path, data=data).status_code == 302
    with app.app_context():
        target = get_db().execute("select * from services where id=102").fetchone()
        assert target["title"] == "Changed"
        assert json.loads(target["lesson_overrides"]) == {"gospel": "Mark 2"}
        assert json.loads(target["proper_overrides"]) == {"collect_of_the_day": 1}
        assert target["offertory_sentence_id"] == 48
        assert json.loads(target["text_order"]) == ["text:68", "text:69"]


def test_templates_are_private_snapshots_with_fresh_dates(
    app, auth_client, user_factory, service_factory
):
    client, owner = auth_client
    other = user_factory(email="other@example.com")
    service_factory(
        owner,
        101,
        service_date="2026-01-04",
        lesson_overrides={"gospel": "John 1"},
        service_option_values={"lords_prayer.form": "contemporary"},
    )
    service_factory(other, 102)
    with app.app_context():
        db = get_db()
        db.execute(
            "insert into service_custom_elements(id,service_id,user_id,title,text) values (1212,101,?,'Blessing','Custom text')",
            (owner,),
        )
        db.execute(
            """update services set text_order='["text:68","custom:1212"]', text_disabled='["custom:1212"]',offertory_sentence_id=48 where id=101"""
        )
        db.commit()
    path = "/services/templates"
    assert client.post(path, data={"name": "Lent", "source_id": 102}).status_code == 404
    assert client.post(path, data={"name": "Lent", "source_id": 101}).status_code == 302
    with app.app_context():
        item = get_db().execute("select * from service_templates").fetchone()
        assert "John 1" not in item["configuration"]
    manage = f"{path}/{item['id']}"
    assert client.post(manage, data={"action": "default"}).status_code == 302
    assert 'data-default="1">Lent' in client.get("/services").text
    assert client.post("/service/101/delete").status_code == 302
    data = {
        "mode": "template",
        "template_id": item["id"],
        "add_mode": "multiple",
        "multi_count": "2",
        "service_dates": ["2027-03-07", "2027-03-14"],
    }
    assert (
        client.post(
            "/services", data={**data, "rite": "Anglican Standard Text"}
        ).status_code
        == 404
    )
    assert client.post("/services", data=data).status_code == 302
    with app.app_context():
        rows = (
            get_db()
            .execute(
                "select * from services where user_id=? order by service_date", (owner,)
            )
            .fetchall()
        )
        assert [r["service_date"] for r in rows] == data["service_dates"]
        assert rows[0]["text_order"] != rows[1]["text_order"]
        for row in rows:
            assert row["offertory_sentence_id"] is None
            assert json.loads(row["lesson_overrides"]) == {}
            assert json.loads(row["service_option_values"]) == {
                "lords_prayer.form": "contemporary"
            }
            custom = (
                get_db()
                .execute(
                    "select * from service_custom_elements where service_id=?",
                    (row["id"],),
                )
                .fetchone()
            )
            assert custom["text"] == "Custom text"
            assert json.loads(row["text_disabled"]) == [f"custom:{custom['id']}"]
            assert json.loads(row["text_order"]) == [
                "text:68",
                f"custom:{custom['id']}",
            ]
    with client.session_transaction() as session:
        session["_user_id"] = str(other)
    assert client.post("/services", data=data).status_code == 404
    assert client.post(manage, data={"action": "delete"}).status_code == 404


def test_options_only_copy_keeps_custom_elements_and_plan_links(
    app, auth_client, service_factory
):
    client, owner = auth_client
    service_factory(
        owner,
        101,
        service_date="2099-01-04",
        service_option_values={"lords_prayer.form": "contemporary"},
    )
    service_factory(
        owner,
        102,
        service_date="2099-01-11",
        text_order='["text:68","custom:1212"]',
        text_disabled='["custom:1212"]',
    )
    with app.app_context():
        db = get_db()
        db.execute(
            "insert into service_custom_elements(id,service_id,user_id,title,text) values (1212,102,?,'Local','Keep')",
            (owner,),
        )
        db.execute(
            "insert into service_pco_links(service_id,pco_service_type_id,pco_plan_id) values (102,'type','plan')"
        )
        db.execute(
            "insert into service_pco_item_links(service_id,ordinarium_token,pco_item_id) values (102,'custom:1212','pc-item')"
        )
        db.commit()
    path = "/service/101/copy-elements"
    data = {"service_ids": "102", "selective": "1"}
    assert client.post(path, data=data).status_code == 400
    default_preview = client.post(path, data={"service_ids": "102"})
    assert "Planning Center plan and published item links" in default_preview.text
    assert "Disconnect" not in default_preview.text
    data["fields"] = "service_option_values"
    preview = client.post(path, data=data)
    assert "Disconnect" not in preview.text
    data["revision"] = revision(preview)
    assert client.post(path, data=data).status_code == 302
    with app.app_context():
        db = get_db()
        row = db.execute("select * from services where id=102").fetchone()
        assert json.loads(row["service_option_values"]) == {
            "lords_prayer.form": "contemporary"
        }
        assert json.loads(row["text_order"]) == ["text:68", "custom:1212"]
        assert json.loads(row["text_disabled"]) == ["custom:1212"]
        assert (
            db.execute(
                "select title from service_custom_elements where id=1212"
            ).fetchone()[0]
            == "Local"
        )
        assert (
            db.execute(
                "select pco_item_id from service_pco_item_links where service_id=102"
            ).fetchone()[0]
            == "pc-item"
        )


def test_season_copy_respects_gateway_batch_limit(
    app, auth_client, service_factory, monkeypatch
):
    from ordinarium.infrastructure import SQLiteGateway

    client, owner = auth_client
    service_factory(owner, 101, service_date="2099-01-04")
    with app.app_context():
        db = get_db()
        db.executemany(
            "insert into service_custom_elements(service_id,user_id,title,text) values (101,?,?,?)",
            [(owner, f"Element {i}", "Custom") for i in range(21)],
        )
        db.executemany(
            "insert into services(id,user_id,service_date,rite) values (?,?,'2099-01-11','Renewed Ancient Text')",
            [(i, owner) for i in range(102, 115)],
        )
        db.commit()
    original = SQLiteGateway.batch

    def bounded_batch(self, statements):
        assert len(statements) <= 50
        assert all(len(statement.params) <= 100 for statement in statements)
        return original(self, statements)

    monkeypatch.setattr(SQLiteGateway, "batch", bounded_batch)
    path = "/service/101/copy-elements"
    data = {"service_ids": [str(i) for i in range(102, 115)]}
    data["revision"] = revision(client.post(path, data=data))
    assert client.post(path, data=data).status_code == 302
    with app.app_context():
        count = (
            get_db()
            .execute(
                "select count(*) from service_custom_elements where service_id between 102 and 114"
            )
            .fetchone()[0]
        )
        assert count == 13 * 21


def test_apply_template_reviews_multiple_services_before_updating(
    app, auth_client, service_factory, user_factory
):
    client, owner = auth_client
    other = user_factory(email="elsewhere@example.com")
    service_factory(
        owner,
        101,
        service_date="2099-01-04",
        text_order="[68,69]",
        lesson_overrides={"gospel": "Source"},
    )
    for service_id in (102, 103):
        service_factory(
            owner,
            service_id,
            service_date=f"2099-01-{11 if service_id==102 else 18}",
            text_order="[69,68]",
            lesson_overrides={"gospel": "Local"},
        )
    service_factory(
        owner, 104, service_date="2099-02-01", rite="Anglican Standard Text"
    )
    service_factory(other, 105, service_date="2099-02-01")
    service_factory(owner, 106, service_date="2001-02-01")
    client.post(
        "/services/templates", data={"name": "Sunday morning", "source_id": 101}
    )
    with app.app_context():
        template_id = get_db().execute("select id from service_templates").fetchone()[0]
    page = client.get("/services").text
    assert (
        page.index("Use rite defaults")
        < page.index("Use saved template")
        < page.index("Copy from existing service")
    )
    assert "Apply template" in page
    path = "/services/apply-template"
    data = {
        "template_id": template_id,
        "service_ids": [102, 103],
        "fields": ["lesson_overrides"],
    }
    for invalid, code in ((104, 400), (105, 404), (106, 400)):
        assert (
            client.post(path, data={**data, "service_ids": [102, invalid]}).status_code
            == code
        )
    preview = client.post(path, data=data)
    assert "Sunday morning" in preview.text and "Apply to 2 services" in preview.text
    assert "January 11, 2099" in preview.text and "January 18, 2099" in preview.text
    with app.app_context():
        assert (
            get_db()
            .execute(
                "select count(*) from services where id in (102,103) and text_order='[69,68]'"
            )
            .fetchone()[0]
            == 2
        )
    data["revision"] = revision(preview)
    result = client.post(path, data=data, follow_redirects=True)
    assert "Applied Sunday morning to 2 services" in result.text
    with app.app_context():
        for row in get_db().execute("select * from services where id in (102,103)"):
            assert json.loads(row["text_order"]) == ["text:68", "text:69"]
            assert json.loads(row["lesson_overrides"]) == {"gospel": "Local"}
    with client.session_transaction() as session:
        session["_user_id"] = str(other)
    assert client.post(path, data={**data, "service_ids": [105]}).status_code == 404


@pytest.mark.parametrize("template", [False, True])
def test_bulk_race(app, auth_client, service_factory, monkeypatch, template):
    from ordinarium.infrastructure import SQLiteGateway

    client, owner = auth_client
    service_factory(owner, 101, service_date="2099-01-04", text_order="[68,69]")
    for sid in range(102, 127):
        service_factory(owner, sid, service_date="2099-01-11", text_order="[69,68]")
    data = {"service_ids": list(range(102, 127))}
    path = "/service/101/copy-elements"
    if template:
        client.post("/services/templates", data={"name": "Morning", "source_id": 101})
        path = "/services/apply-template"
        with app.app_context():
            data["template_id"] = (
                get_db().execute("select id from service_templates").fetchone()[0]
            )
    data["revision"] = revision(client.post(path, data=data))
    original = SQLiteGateway.batch

    def inject_change(self, statements):
        if (
            "insert into service_history" in statements[0].sql
            and statements[0].params[1] == 114
        ):
            self.execute("update services set revision=1 where id=114")
        return original(self, statements)

    monkeypatch.setattr(SQLiteGateway, "batch", inject_change)
    response = client.post(path, data=data)
    assert response.status_code == 409
    assert "12 of 25 services updated" in response.text
    assert "Changed elsewhere (1)" in response.text
    assert "Not applied (11)" in response.text
    assert "Not attempted (1)" in response.text
    assert 'name="revision"' not in response.text
    unresolved = re.findall(r'name="service_ids" value="(\d+)"', response.text)
    assert list(map(int, unresolved)) == list(range(114, 127))
    assert (
        'name="template_id"' in response.text
        if template
        else 'name="fields" value="custom"' in response.text
    )
    with app.app_context():
        db = get_db()
        assert (
            db.execute(
                "select count(*) from service_history where kind='undo'"
            ).fetchone()[0]
            == 12
        )
        db.execute(
            "update services set text_order='[70]', revision=revision+1 where id=102"
        )
        db.commit()
    del data["revision"]
    data["service_ids"] = unresolved
    preview = client.post(path, data=data)
    assert "Apply to 13 services" in preview.text
    data["revision"] = revision(preview)
    assert client.post(path, data=data).status_code == 302
    with app.app_context():
        db = get_db()
        assert (
            db.execute("select text_order from services where id=102").fetchone()[0]
            == "[70]"
        )
        assert db.execute(
            "select count(distinct service_id),count(*) from service_history where kind='undo'"
        ).fetchone()[:] == (25, 25)


@pytest.mark.parametrize("committed", [False, True, None])
def test_copy_bridge_error(app, auth_client, service_factory, monkeypatch, committed):
    from ordinarium.infrastructure import SQLiteGateway

    client, owner = auth_client
    for sid in [101, 102]:
        service_factory(owner, sid, service_date="2099-01-04")
    data = {"service_ids": ["102"], "fields": ["enabled"]}
    path = "/service/101/copy-elements"
    data["revision"] = revision(client.post(path, data=data))
    original = SQLiteGateway.batch

    def interrupted(self, statements):
        if committed:
            original(self, statements)
        raise TimeoutError()

    if committed is None:
        lookup = SQLiteGateway.fetch_one

        def offline(self, sql, params=()):
            if "kind='undo' and label=?" in sql:
                raise TimeoutError()
            return lookup(self, sql, params)

        monkeypatch.setattr(SQLiteGateway, "fetch_one", offline)
    monkeypatch.setattr(SQLiteGateway, "batch", interrupted)
    response = client.post(path, data=data)
    if committed is None:
        assert response.status_code == 503
        assert "0 of 1 service confirmed updated" in response.text
        assert 'href="/service/102"' in response.text
        assert 'name="service_ids"' not in response.text
    elif committed:
        assert response.status_code == 302
    else:
        assert response.status_code == 503
        assert 'name="fields" value="enabled"' in response.text
        assert "Review 1 remaining service" in response.text
