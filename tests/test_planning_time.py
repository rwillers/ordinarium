import json
import pytest
from ordinarium.planning_time import offset_for, validate_schedule
from ordinarium.db import get_db
from ordinarium.service_copy import (
    create_service_from_copy,
    load_service_copy_source,
    template_configuration,
    REUSABLE,
)


def test_wall_clock_and_dst():
    settings = {"time": "08:00", "zone": "America/New_York"}
    assert offset_for("2027-03-07", settings) == 300
    assert offset_for("2027-03-14", settings) == 240
    assert offset_for("2027-03-07", None) is None
    with pytest.raises(ValueError, match="does not exist"):
        offset_for("2027-03-14", dict(settings, time="02:30"))
    ambiguous = dict(settings, time="01:30")
    with pytest.raises(ValueError, match="twice"):
        offset_for("2027-11-07", ambiguous)
    assert [offset_for("2027-11-07", dict(ambiguous, fold=i)) for i in (0, 1)] == [
        240,
        300,
    ]
    with pytest.raises(ValueError):
        validate_schedule("2027-03-07", dict(settings, zone="Bad/Zone"))


def test_schedule_and_template_origin_recovery(app, auth_client, service_factory):
    from ordinarium.db import get_database_gateway

    client, owner = auth_client
    service_factory(owner, 101, service_date="2099-01-04", text_order="[68]")
    original = client.post(
        "/service/101/custom-element",
        data={"title": "Prayer", "text": "Original", "autosave": "1"},
    ).json["custom_id"]
    with app.app_context():
        gateway = get_database_gateway()
        source = template_configuration(load_service_copy_source(gateway, 101, owner))
        settings = {
            "time": "08:00",
            "zone": "America/New_York",
            "location": "Chapel",
            "original": source,
        }
        sid = create_service_from_copy(
            gateway,
            owner,
            source,
            {"service_date": "2099-01-11", "planning_metadata": settings},
            REUSABLE,
        )
        custom = gateway.fetch_one(
            "select id from service_custom_elements where service_id=?", (sid,)
        )["id"]
        assert custom != original
    client.post(f"/service/{sid}/delete")
    with app.app_context():
        entry = (
            get_db()
            .execute("select id from service_history where kind='deleted'")
            .fetchone()[0]
        )
    assert client.post(f"/services/deleted/{entry}/restore").status_code == 302
    with app.app_context():
        data = json.loads(
            get_db()
            .execute("select planning_metadata from services where id=?", (sid,))
            .fetchone()[0]
        )
    assert data == dict(settings, origins={f"custom:{custom}": f"custom:{original}"})
    assert "08:00 · Chapel" in client.get("/services").text
