"""Tests use invented fixtures only. Do not use live ESV text or API keys."""

import json
from unittest.mock import MagicMock

from ordinarium import scripture
from ordinarium.db import get_database_gateway
from ordinarium.esv_preview import appointment, PSALM_LENGTHS
from ordinarium.reading_choices import available_choices
from test_reading_choices import save


def test_limits():
    assert len(PSALM_LENGTHS) == 150
    assert len(appointment("Psalm (119)")[2]) == 176
    assert appointment("I Corinthians (1:3–9)")[0] == "1 Corinthians 1:3-9"
    assert appointment("Titus (1:1-22)")
    for ref in (
        "Titus (1:1-23)",
        "Jonah (1:1-24)",
        "Psalm 151",
        "John 3:1-501",
        "Sirach 4:1",
        "John 1:1a",
        "John 1:2,6",
        "John 1:2-2:4",
    ):
        assert not appointment(ref)


def test_access_and_retirement(
    app, auth_client, user_factory, service_factory, monkeypatch
):
    client, owner = auth_client
    service_factory(owner, 811, service_date="2024-12-01")
    service_factory(
        user_factory(email="other.reader@example.org"), 812, service_date="2024-12-01"
    )
    with app.app_context():
        first = available_choices("2024-12-01", "AdventI")["lesson_1"][0]
    path = "/service/811/esv-preview"
    data = dict(appointment_id=first["id"], lesson_key="lesson_1", portion="short")
    get = MagicMock()
    monkeypatch.setattr(scripture.requests, "get", get)
    assert client.post(path, data=data).status_code == 404
    app.config.update(ESV_PREVIEWS_ENABLED=True, WEB_DISABLED=True)
    assert client.post("/service/812/esv-preview", data=data).status_code == 404
    for change in [
        dict(q="John"),
        dict(appointment_id="invalid"),
        dict(lesson_key="gospel"),
        dict(portion="all"),
    ]:
        assert client.post(path, data=dict(data, **change)).status_code == 400
    assert not get.called
    response = get.return_value.__enter__.return_value
    response.status_code = 429
    assert client.post(path, data=data).status_code == 503
    assert 'value="WEB"' in client.get("/settings").text
    response.status_code = 200

    def result(start):
        return [
            json.dumps(
                dict(
                    canonical="Zechariah 14:3–9",
                    passages=[
                        " ".join(f"[{n}] Sample {n}" for n in range(start, 10))
                        + " (ESV)"
                    ],
                )
            ).encode()
        ]

    response.iter_content.return_value = result(4)
    assert client.post(path, data=data).status_code == 503
    response.iter_content.return_value = result(3)
    preview = client.post(path, data=data)
    assert preview.cache_control.no_store and preview.json["text"].endswith("(ESV)")
    assert preview.json["webRetired"]
    assert "worker-managed" not in preview.text
    assert 'value="WEB"' not in client.get("/settings").text
    assert save(client, 811, "lesson_1", first["id"], source="WEB").status_code == 400
    assert "Sample 3" not in client.get("/service/811/view").text
    with app.app_context():
        assert (
            get_database_gateway().fetch_one(
                "select lesson_overrides from services where id=811"
            )["lesson_overrides"]
            == "{}"
        )
    notice = client.get("/copyright").text
    assert "Scripture quotations marked" in notice and "500 verses" in notice


def test_unmetered_credential_does_not_activate(monkeypatch):
    from ordinarium import create_app

    monkeypatch.setenv("ESV_API_TOKEN", "synthetic")
    monkeypatch.setenv("ESV_PREVIEWS_ENABLED", "true")
    monkeypatch.setenv("WEB_DISABLED", "true")
    config = create_app().config
    assert not config["ESV_PREVIEWS_ENABLED"] and not config["WEB_DISABLED"]
    assert "ESV_API_TOKEN" not in config
