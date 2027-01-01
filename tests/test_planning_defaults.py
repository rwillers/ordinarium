import json
import re

import pytest

from ordinarium.db import get_db, get_database_gateway
from ordinarium.planning_defaults import resolve_defaults, template_choices
from ordinarium.planning_routes import save_personal_settings

RITE = "Renewed Ancient Text"


def sign_in(client, uid):
    with client.session_transaction() as session:
        session["_user_id"] = str(uid)
        session["_fresh"] = True


def test_publish_with_membership_and_private_snapshot(
    app, auth_client, user_factory, service_factory
):
    client, owner = auth_client
    member = user_factory(email="planner@example.com")
    other = user_factory(email="another@example.com")
    stranger = user_factory(email="stranger@example.com")
    service_factory(
        owner,
        101,
        title="Private name",
        service_date="2099-01-04",
        lesson_overrides={"reading": "Private reference"},
        service_option_values={
            "prayers.adversity.especially_names": "Private prayer",
            "lords_prayer.form": "contemporary",
        },
        text_order='["text:68","custom:1001"]',
    )
    with app.app_context():
        db = get_db()
        db.execute(
            "insert into service_custom_elements(id,service_id,user_id,title,text) values (1001,101,?,'Welcome','Shared wording')",
            (owner,),
        )
        db.commit()

    def parish(action, **kwargs):
        return client.post("/settings/parish", data={"action": action, **kwargs})

    assert parish("create", name="St John", zone="America/New_York").status_code == 302
    assert "Manage St John" in client.get("/settings").text
    assert (
        client.post(
            "/services/templates",
            data={
                "name": "Early",
                "source_id": 101,
                "time": "08:00",
                "export_format": "docx",
            },
        ).status_code
        == 302
    )
    with app.app_context():
        pid = get_db().execute("select id from parishes").fetchone()[0]
        tid = get_db().execute("select id from service_templates").fetchone()[0]
    path = f"/services/templates/{tid}/publish"
    review = client.get(path)
    assert "Shared wording" in review.text
    assert "Private reference" not in review.text
    assert "Private name" not in review.text
    assert client.post(path).status_code == 409
    token = re.search(r'name="review" value="([^"]+)"', review.text)[1]
    assert client.post(path, data={"review": token}).status_code == 302
    assert client.post(path, data={"review": token}).status_code == 409
    for email in ("planner@example.com", "another@example.com"):
        assert parish("invite", parish_id=pid, email=email).status_code == 302
    with app.app_context():
        db = get_database_gateway()
        shared = template_choices(db, owner)[1]
        assert "custom:1001" not in shared["configuration"]
        assert "Private prayer" not in shared["configuration"]
        assert "contemporary" in shared["configuration"]
        assert not template_choices(db, member)
        assert not template_choices(db, stranger)
        with pytest.raises(ValueError):
            resolve_defaults(db, stranger, RITE, shared["id"])
    sign_in(client, stranger)
    assert parish("accept", parish_id=pid).status_code == 404
    for user in (member, other):
        sign_in(client, user)
        assert "Accept invitation" in client.get("/settings").text
        assert parish("accept", parish_id=pid).status_code == 302
        assert parish("remove", parish_id=pid, member_id=owner).status_code == 404
        assert client.get(path).status_code == 404
        assert "Private name" not in client.get("/services").text
        with app.app_context():
            db = get_database_gateway()
            assert len(template_choices(db, user)) == 1
            assert resolve_defaults(db, user, RITE)[1]["time"] == "10:00"
            save_personal_settings(db, user, "", True)
            assert resolve_defaults(db, user, RITE)[1]["time"] == "08:00"
        response = client.post(
            "/services",
            data={
                "mode": "template",
                "template_id": shared["id"],
                "service_date": "2099-01-11",
            },
        )
        assert response.status_code == 302
    sign_in(client, member)
    assert (
        client.post(
            "/services/presets",
            data=dict(
                template_id=shared["id"],
                name="Shared season",
                season="Advent",
                fields="custom",
            ),
        ).status_code
        == 302
    )
    assert "Shared season" in client.get("/services/presets").text
    sign_in(client, owner)
    assert parish("remove", parish_id=pid, member_id=member).status_code == 302
    sign_in(client, member)
    assert "Shared season" not in client.get("/services/presets").text
    sign_in(client, owner)
    with app.app_context():
        db = get_database_gateway()
        assert not template_choices(db, member)
        assert len(template_choices(db, other)) == 1
        row = db.fetch_one(
            "select planning_metadata from services where user_id=?", (member,)
        )
        data = json.loads(row["planning_metadata"])
        assert data["zone"] == "America/New_York"
        assert data["original"]["custom_rows"][0]["text"] == "Shared wording"
        token = data["original"]["custom_rows"][0]["id"]
        assert isinstance(token, str) and len(token) == 32
        assert list(data["origins"].values()) == [f"custom:{token}"]
        db.execute("update users set deleted_at=current_timestamp where id=?", (owner,))
        assert not template_choices(db, other)


def test_schedule_checks_revision_and_undo(app, auth_client, service_factory):
    client, owner = auth_client
    service_factory(owner, 101, service_date="2027-11-07")
    path = "/service/101/schedule"
    data = dict(
        time="01:15",
        zone="America/New_York",
        location="Chapel",
        revision=0,
        export_format="docx",
    )
    assert "occurs twice" in client.post(path, data=data).text
    data["fold"] = "1"
    assert client.post(path, data=data).status_code == 302
    assert client.post(path, data=data).status_code == 409
    assert "Chapel" in client.get(path).text
    body = client.get("/service/101").text
    assert body.index("Export to Word") < body.index("Export to PDF")
    assert (
        client.post(
            "/service/101/history", data={"action": "undo", "revision": 1}
        ).status_code
        == 302
    )
    with app.app_context():
        assert (
            get_db()
            .execute("select planning_metadata from services where id=101")
            .fetchone()[0]
            is None
        )


def test_personal_preferences_require_valid_zone_and_type(
    app, auth_client, service_factory
):
    client, owner = auth_client
    service_factory(owner, 101, service_date="2099-01-04")
    form = dict(name="Early", source_id=101)
    assert (
        client.post(
            "/services/templates", data={**form, "zone": "Never/Happens"}
        ).status_code
        == 400
    )
    assert client.post("/services/templates", data=form).status_code == 302
    with app.app_context():
        item = template_choices(get_database_gateway(), owner)[0]
    path = f"/services/templates/{item['id']}/preferences"
    assert client.get(path).status_code == 200
    assert (
        client.post(path, data=dict(pco_service_type_id="unavailable")).status_code
        == 400
    )
    assert (
        client.post(
            path, data=dict(time="08:00", zone="America/New_York", export_format="docx")
        ).status_code
        == 302
    )
    assert (
        client.post(
            f"/services/templates/{item['id']}", data={"action": "default"}
        ).status_code
        == 302
    )
    with app.app_context():
        db = get_database_gateway()
        assert resolve_defaults(db, owner, RITE)[1]["time"] == "10:00"
        assert resolve_defaults(db, owner, RITE, item["id"])[1]["time"] == "08:00"
