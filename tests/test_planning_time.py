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


def test_repeated_copies_preserve_custom_origins_only(
    app, auth_client, service_factory
):
    from ordinarium.db import get_database_gateway

    client, owner = auth_client
    service_factory(owner, 102, service_date="2099-01-04")
    for text in ("First", "Second"):
        client.post(
            "/service/102/custom-element",
            data={"title": "Prayer", "text": text, "autosave": "1"},
        )
    with app.app_context():
        gateway = get_database_gateway()
        source = load_service_copy_source(gateway, 102, owner)
        original = {row["text"]: f"custom:{row['id']}" for row in source["custom_rows"]}
        assert len(original) == 2
        for day, metadata in [("11", {"location": "Chapel"}), ("18", {})]:
            sid = create_service_from_copy(
                gateway,
                owner,
                source,
                {"service_date": f"2099-01-{day}", "planning_metadata": metadata},
                REUSABLE,
            )
            source = load_service_copy_source(gateway, sid, owner)
            saved = gateway.fetch_one(
                "select planning_metadata from services where id=?", (sid,)
            )
            expected = {
                f"custom:{row['id']}": original[row["text"]]
                for row in source["custom_rows"]
            }
            assert json.loads(saved["planning_metadata"]) == dict(
                metadata, origins=expected
            )


def test_date_edit_revalidates_schedule_and_history(app, auth_client, service_factory):
    client, owner = auth_client
    service_factory(owner, 801, service_date="2027-03-07")
    path = "/service/801"
    assert (
        client.post(
            path + "/schedule",
            data=dict(
                revision=0, time="01:30", zone="America/New_York", location="Chapel"
            ),
        ).status_code
        == 302
    )

    def saved():
        with app.app_context():
            day, revision, meta = (
                get_db()
                .execute(
                    "select service_date,revision,planning_metadata from services where id=801"
                )
                .fetchone()
            )
            return day, revision, json.loads(meta)

    original = saved()
    for bad_date in ("2027-02-29", "bad", "20270307", "9999-12-31"):
        result = client.patch(path, data=dict(service_date=bad_date))
        assert result.status_code == 400 and "valid service date" in result.text
    change = dict(service_date="2027-11-07", autosave=1)
    assert (
        client.patch(path, data=change, headers={"X-Service-Revision": "0"}).status_code
        == 409
    )
    error = client.patch(path, data=change)
    assert (
        error.status_code == 400
        and "occurs twice on Sunday, November 7, 2027" in error.json["error"]
    )
    assert saved() == original
    assert client.patch(path, data=dict(change, fold="1")).json["ok"]
    repeated = saved()
    assert repeated == ("2027-11-07", 2, dict(original[2], fold=1))
    assert (
        client.patch(path, data=dict(change, service_date="2028-11-05")).status_code
        == 400
    )
    assert saved() == repeated
    assert client.patch(path, data=dict(change, service_date="2027-11-14")).json["ok"]
    assert saved() == ("2027-11-14", 3, original[2])
    assert (
        client.post(path + "/history", data=dict(revision=3, action="undo")).status_code
        == 302
    )
    assert saved() == ("2027-11-07", 4, repeated[2])


def test_date_only_patch_preserves_inclusion_and_order(
    app, auth_client, service_factory
):
    client, owner = auth_client
    order, disabled = '["text:69","text:68"]', '["text:69"]'
    service_factory(
        owner, 802, service_date="2027-03-07", text_order=order, text_disabled=disabled
    )
    for day, fields, expected in [
        ("2027-03-14", {}, (order, disabled)),
        ("2027-03-21", {"disabled": ""}, (order, "[]")),
        ("2027-03-28", {"ids": ""}, ("[]", "[]")),
    ]:
        response = client.patch(
            "/service/802", data=dict(service_date=day, autosave=1, **fields)
        )
        assert response.json["ok"]
        with app.app_context():
            row = (
                get_db()
                .execute(
                    "select service_date,text_order,text_disabled from services where id=802"
                )
                .fetchone()
            )
            assert tuple(row) == (day, *expected)


def test_date_change_keeps_unexpected_errors_private(
    auth_client, service_factory, monkeypatch
):
    client, owner = auth_client
    service_factory(owner, 803, service_date="2027-03-07")

    def fail(*args, **kwargs):
        raise ValueError("internal details")

    monkeypatch.setattr("ordinarium.service_persist_routes.validate_schedule", fail)
    for autosave in ("0", "1"):
        result = client.patch(
            "/service/803", data=dict(service_date="2027-03-14", autosave=autosave)
        )
        assert result.status_code == 400
        assert "Check the service schedule" in result.text
        assert "internal details" not in result.text
