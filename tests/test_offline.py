from datetime import datetime, timezone
from ordinarium.db import get_db
from ordinarium.offline import removal_time
from test_reading_rendering import readings


def test_expiry_in_service_zone():
    now = datetime(2027, 3, 12, 12, tzinfo=timezone.utc)
    expires, zone = removal_time("2027-03-14", "America/New_York", "Europe/London", now)
    assert (
        zone == "America/New_York"
        and expires.isoformat() == "2027-03-16T04:00:00+00:00"
    )
    for day in (None, "2027-01-01"):
        expires, zone = removal_time(day, "Unknown", "Europe/London", now)
        assert zone == "Europe/London" and (expires - now).days == 2


def test_offline_checks_owner_and_reviewed_version(
    app, auth_client, user_factory, service_factory
):
    client, owner = auth_client
    path = "/service/733/offline"
    service_factory(
        owner,
        733,
        service_date="2027-03-07",
        lesson_overrides=readings(gospel="John 3:16a"),
    )
    service_factory(
        user_factory(email="outside@example.org"), 734, service_date="2027-03-07"
    )
    assert client.post("/service/734/offline").status_code == 404
    result = client.post(path)
    assert result.cache_control.no_store
    info = result.json
    assert not info["blocked"] and info["messages"] and "html" not in info
    copy = client.post(path, data=dict(stamp=info["stamp"])).json
    assert "data-reader-offline" in copy["html"] and "csrf-token" not in copy["html"]
    assert "data-celebrate" not in copy["html"] and "John" in copy["html"]
    with app.app_context():
        db = get_db()
        db.execute("update services set revision=revision+1 where id=733")
        db.commit()
    assert client.post(path, data=dict(stamp=info["stamp"])).status_code == 409
    client.post(
        "/service/733/custom-element",
        data=dict(title="Local", text="{{unfinished}}", autosave="1"),
    )
    blocked = client.post(path).json
    assert blocked["blocked"]
    assert "html" not in client.post(path, data=dict(stamp=blocked["stamp"])).json


def test_download_never_calls_preview(auth_client, service_factory, monkeypatch):
    client, owner = auth_client
    choice = readings(gospel="John 3:16")
    choice["_readings"]["gospel"]["source"] = "ESV"

    def forbidden(*args, **kwargs):
        raise AssertionError("No preview egress")

    monkeypatch.setattr("ordinarium.esv_preview.fetch_esv_preview", forbidden)
    service_factory(owner, 735, service_date="2027-03-07", lesson_overrides=choice)
    path = "/service/735/offline"
    info = client.post(path).json
    assert info["messages"]
    copy = client.post(path, data=dict(stamp=info["stamp"])).json
    assert "John" in copy["html"] and "esv-preview" not in copy["html"]
