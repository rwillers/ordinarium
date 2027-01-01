import json
from datetime import date
from ordinarium.db import get_db
from ordinarium.home import coming_sunday


def calendar_fixture(app, owner, other, service_factory):
    sunday = coming_sunday(date.today())
    service_factory(owner, 201, service_date=sunday.isoformat(), title="Early service")
    service_factory(
        other, 202, service_date=sunday.isoformat(), title="Private service"
    )
    morning = dict(
        time="08:00",
        zone="America/New_York",
        location="Nave",
        rite="Renewed Ancient Text",
    )
    late = dict(morning, time="10:00")
    with app.app_context():
        db = get_db()
        db.executemany(
            "update services set planning_metadata=? where id=?",
            [(json.dumps(morning), 201), (json.dumps(late), 202)],
        )
        for uid, name, active in [
            (owner, "Sunday pattern", True),
            (owner, "Inactive pattern", False),
            (other, "Private pattern", True),
        ]:
            db.execute(
                "insert into planning_library(user_id,kind,key,data) values (?,'schedule',?,?)",
                (
                    uid,
                    name.split()[0],
                    json.dumps(
                        dict(name=name, active=active, weekday=6, slots=[morning, late])
                    ),
                ),
            )
        db.commit()
    return sunday


def test_calendar_and_home_respect_membership_and_saved_times(
    app, auth_client, user_factory, service_factory
):
    client, owner = auth_client
    sunday = calendar_fixture(
        app, owner, user_factory(email="other@example.com"), service_factory
    )
    assert app.test_client().get("/services/calendar").status_code == 302
    assert client.get("/services/calendar?month=2027-13").status_code == 400
    assert "Sunday pattern" not in client.get("/calendar-lookup").text
    month = client.get(f"/services/calendar?month={sunday:%Y-%m}")
    assert month.status_code == 200
    assert "Planned · 08:00" in month.text
    assert "Missing · 10:00" in month.text
    home = client.get("/").text
    for content in (home, month.text):
        assert f"day={sunday.isoformat()}&amp;pattern=Sunday" in content
        assert "Private pattern" not in content and "Inactive pattern" not in content
        assert "Private service" not in content
    assert f"Plan {sunday.strftime('%A, %B %-d, %Y')} · 10:00" in home
    assert f"Plan {sunday.strftime('%A, %B %-d, %Y')} · 08:00" not in home
    assert "Christmas" in client.get("/services/calendar?month=2027-12").text
    assert "month=2028-01" in client.get("/services/calendar?month=2027-12").text
