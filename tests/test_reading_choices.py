import json

from ordinarium.db import get_database_gateway, get_db
from ordinarium.reading_choices import available_choices, selections, extra_readings
from ordinarium.service_copy import create_service_from_copy, load_service_copy_source


def read(app, sid):
    with app.app_context():
        return json.loads(
            get_db()
            .execute("select lesson_overrides from services where id=?", (sid,))
            .fetchone()[0]
            or "{}"
        )


def save(client, sid, key, item_id, **options):
    data = dict(
        lesson_key=key,
        lesson_mode="default",
        appointment_id=item_id,
        source="ESV",
        display="reference",
        portion="long",
    )
    data.update(options)
    return client.post(
        f"/service/{sid}/lesson-passage",
        data=data,
        headers={"Accept": "application/json"},
    )


def test_advent_portions_and_history(app, auth_client, service_factory, user_factory):
    client, owner = auth_client
    service_factory(owner, 101, service_date="2024-12-01")
    service_factory(
        user_factory(email="another@example.org"), 102, service_date="2024-12-01"
    )
    with app.app_context():
        choices = available_choices("2024-12-01", "AdventI")
    lesson, psalm = choices["lesson_1"][0], choices["psalm"][0]
    assert (lesson["long"], lesson["short"]) == (
        "Zechariah (14:1-9)",
        "Zechariah (14:3-9)",
    )
    assert (psalm["long"], psalm["short"]) == ("Psalm (50)", "Psalm (50:1-6)")
    assert save(client, 102, "lesson_1", lesson["id"]).status_code == 404
    for invalid in [
        dict(source="NRSV", display="full"),
        dict(source="NEW_COVERDALE"),
        dict(portion="fragment"),
        dict(lesson_mode="omit"),
        dict(source="other"),
    ]:
        assert save(client, 101, "lesson_1", lesson["id"], **invalid).status_code == 400
    assert save(client, 101, "lesson_1", psalm["id"]).status_code == 400
    assert not read(app, 101)
    result = save(client, 101, "lesson_1", lesson["id"], source="WEB", display="full")
    assert result.json["selection"]["citation"] == lesson["long"]
    assert (
        save(
            client, 101, "psalm", psalm["id"], source="NEW_COVERDALE", portion="short"
        ).status_code
        == 200
    )
    stored = read(app, 101)
    assert stored["psalm"] == psalm["short"]
    assert selections(stored)["psalm"]["source"] == "NEW_COVERDALE"
    assert selections(stored)["lesson_1"]["display"] == "full"
    with app.app_context():
        db = get_database_gateway()
        copy = create_service_from_copy(
            db,
            owner,
            load_service_copy_source(db, 101, owner),
            {"service_date": "2025-01-05"},
            ["lesson_overrides"],
        )
    assert read(app, copy) == stored
    assert (
        client.post(
            "/service/101/history", data={"action": "undo", "revision": 2}
        ).status_code
        == 302
    )
    assert "psalm" not in selections(read(app, 101))
    assert (
        client.post(
            "/service/101/history", data={"action": "redo", "revision": 3}
        ).status_code
        == 302
    )
    assert read(app, 101) == stored
    assert (
        client.post(
            "/service/101/lesson-passage",
            data={"lesson_key": "lesson_1", "lesson_mode": "default"},
        ).status_code
        == 302
    )
    assert "lesson_1" not in selections(read(app, 101))


def test_procession_and_vigil_appointments(app, auth_client, service_factory):
    client, owner = auth_client
    service_factory(
        owner, 110, service_date="2027-03-21", observance_handle="PalmSunday"
    )
    service_factory(
        owner, 111, service_date="2027-03-27", observance_handle="EasterEve"
    )
    with app.app_context():
        palm = available_choices("2027-03-21", "PalmSunday")
        vigil = available_choices("2027-03-27", "EasterEve")
    for key in ("procession_gospel", "gospel"):
        assert save(client, 110, key, palm[key][0]["id"]).status_code == 200
    stored = read(app, 110)
    assert stored["procession_gospel"] != stored["gospel"]
    assert "11:1" in stored["procession_gospel"]
    assert (
        save(client, 111, "vigil_psalm", vigil["vigil_psalm"][0]["id"]).status_code
        == 200
    )
    assert "Psalm (114)" in client.get("/service/111").text
    assert (
        save(client, 111, "lesson_1:1", vigil["lesson_1:1"][0]["id"]).status_code == 200
    )
    choice = vigil["psalm:1"][1]
    assert (
        save(client, 111, "psalm:1", choice["id"], lesson_mode="canonical").status_code
        == 200
    )
    assert read(app, 111)["psalm:1"] == choice["long"]
    assert save(client, 111, "psalm:1", "", lesson_mode="omit").status_code == 200
    data = read(app, 111)
    assert "psalm:1" not in data and "lesson_1:1" in data
    assert selections(data)["psalm:1"]["mode"] == "omit"
    assert data["vigil_psalm"] == "Psalm (114)"
    assert extra_readings({"unmapped:9": []}, {})[0]["missing"]
