import json, re
from ordinarium.db import get_db
from ordinarium.service_defaults import DEFAULT_RITE
from ordinarium import date_review

PATH = "/services/schedule"
REVIEW = "/services/review-dates"


def pattern(**changes):
    data = dict(
        day="2027-03-07",
        weekday="6",
        span="range",
        end="2027-03-14",
        time=["08:00", "10:00"],
        base=[DEFAULT_RITE] * 2,
        zone=["America/New_York"] * 2,
        location=["Chapel", "Nave"],
    )
    return {**data, **changes}


def token(page):
    assert page.status_code == 200
    return re.search('name="ticket" value="([^"]+)"', page.text)[1]


def test_saved_schedule_retry_and_collisions(
    app, auth_client, service_factory, monkeypatch
):
    client, owner = auth_client
    assert client.get(PATH).status_code == 200
    service_factory(owner, 102, service_date="2027-03-07")
    with app.app_context():
        db = get_db()
        db.execute(
            "update services set planning_metadata=? where id=102",
            (
                json.dumps(
                    dict(time="08:00", zone="America/New_York", location="Chapel")
                ),
            ),
        )
        db.commit()
    saved = client.post(
        PATH,
        data=pattern(name="Early and late", save="1", active="1"),
        follow_redirects=True,
    )
    assert "Early and late" in saved.text
    page = client.post(PATH, data=pattern())
    assert "3 to create" in page.text and "View existing" in page.text
    original = date_review.create_service
    calls = []

    def interrupt(*args):
        calls.append(1)
        if len(calls) == 2:
            raise RuntimeError("network")
        return original(*args)

    monkeypatch.setattr(date_review, "create_service", interrupt)
    data = dict(ticket=token(page), confirm="1")
    partial = client.post(REVIEW, data=data)
    assert (
        "Creation interrupted" in partial.text
        and "Created · View service" in partial.text
    )
    for _ in range(2):
        assert client.post(REVIEW, data=data).status_code == 302
    with app.app_context():
        rows = (
            get_db()
            .execute(
                "select service_date,json_extract(planning_metadata,'$.time') from services order by 1,2"
            )
            .fetchall()
        )
        assert [tuple(r) for r in rows] == [
            (d, t) for d in ("2027-03-07", "2027-03-14") for t in ("08:00", "10:00")
        ]
    second = client.post(PATH, data=pattern())
    assert "0 to create" in second.text
    assert (
        client.post(
            REVIEW, data=dict(ticket=token(second), confirm="1", action_0="another")
        ).status_code
        == 302
    )
    with app.app_context():
        assert get_db().execute("select count(*) from services").fetchone()[0] == 5


def test_cross_year_long_and_dst(auth_client):
    client, _ = auth_client
    assert (
        "Jan 02, 2028"
        in client.post(PATH, data=pattern(day="2027-12-26", span="season")).text
    )
    assert "26 proposed" in client.post(PATH, data=pattern(end="2027-05-30")).text
    fold = client.post(
        PATH, data=pattern(day="2027-11-07", span="day", time=["01:15", "10:00"])
    )
    assert "UTC-4" in fold.text and "UTC-5" in fold.text
    gap = client.post(PATH, data=pattern(time=["02:15", "08:00"]))
    assert "does not exist" in gap.text


def test_ordinary_time_includes_weeks_around_named_sundays():
    from ordinarium.recurrence import days_for

    days = days_for({"day": "2027-06-07", "span": "season"}, 0)
    assert str(days[0]) == "2027-05-17"
    assert str(days[-1]) == "2027-11-22"
