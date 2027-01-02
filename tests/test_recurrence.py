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
                "select service_date,json_extract(planning_metadata,'$.time') from services where user_id=? order by 1,2",
                (owner,),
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
        assert (
            get_db()
            .execute("select count(*) from services where user_id=?", (owner,))
            .fetchone()[0]
            == 5
        )


def test_cross_year_long_and_dst(auth_client):
    client, _ = auth_client
    assert (
        "Sunday, January 2, 2028"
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


def test_march_templates_and_plan_times(app, auth_client, service_factory):
    from ordinarium.pco_schedule import creation_schedule
    from ordinarium.pco_sync import _build_plan_time_range

    client, owner = auth_client
    for sid, name in [(101, "Early"), (102, "Sung")]:
        service_factory(owner, sid, title=name, service_date="2026-01-01")
        assert (
            client.post(
                "/services/templates", data=dict(name=name, source_id=sid)
            ).status_code
            == 302
        )
    with app.app_context():
        bases = [
            r[0]
            for r in get_db().execute(
                "select id from service_templates where user_id=? order by name",
                (owner,),
            )
        ]
    page = client.post(PATH, data=pattern(base=bases))
    assert "Fourth Sunday" in page.text and "Fifth Sunday" in page.text
    assert (
        client.post(REVIEW, data=dict(ticket=token(page), confirm="1")).status_code
        == 302
    )
    with app.app_context():
        rows = (
            get_db()
            .execute(
                "select * from services where user_id=? and service_date like '2027-%' order by service_date,json_extract(planning_metadata,'$.time')",
                (owner,),
            )
            .fetchall()
        )
        assert [json.loads(r["planning_metadata"])["template_name"] for r in rows] == [
            "Early",
            "Sung",
        ] * 2
        times = [creation_schedule(r, {"pco_plan_zone": "Asia/Tokyo"}) for r in rows]
        assert [
            _build_plan_time_range(t["date"], t["time"], t["offset"])[0] for t in times
        ] == [
            "2027-03-07T13:00:00Z",
            "2027-03-07T15:00:00Z",
            "2027-03-14T12:00:00Z",
            "2027-03-14T14:00:00Z",
        ]


def test_saved_custom_days_and_weekly_coverage(app, auth_client):
    from datetime import date
    from ordinarium.planning_calendar import missing_slots

    client, owner = auth_client
    saved = client.post(
        PATH,
        data=pattern(
            name="Early week",
            save="1",
            active="1",
            weekday="custom",
            selected_days=["0", "2", "2"],
        ),
        follow_redirects=True,
    )
    assert saved.status_code == 200 and "Early week" in saved.text
    with app.app_context():
        row = (
            get_db()
            .execute(
                "select data from planning_library where kind='schedule' and user_id=?",
                (owner,),
            )
            .fetchone()
        )
        data = dict(json.loads(row[0]), key="saved")
    assert data["weekdays"] == [0, 2]
    assert len(missing_slots(date(2027, 3, 8), [], [data])) == 2
    assert len(missing_slots(date(2027, 3, 10), [], [data])) == 2
    assert not missing_slots(date(2027, 3, 9), [], [data])
    for invalid in ([], ["7"], ["1", "-1"]):
        assert (
            client.post(
                PATH, data=pattern(weekday="custom", selected_days=invalid)
            ).status_code
            == 400
        )


def test_daily_weekdays_and_custom_ranges(auth_client):
    client, _ = auth_client
    for repeat, count in [("daily", 16), ("weekdays", 10), ("custom", 4)]:
        response = client.post(
            PATH, data=pattern(weekday=repeat, selected_days=["1", "3"])
        )
        assert f"{count} proposed" in response.text
        assert ("Sunday, March 7, 2027" in response.text) == (repeat == "daily")
        assert ("Monday, March 8, 2027" in response.text) == (repeat != "custom")
    leap = client.post(
        PATH, data=pattern(day="2028-02-01", span="month", weekday="daily")
    )
    assert "58 proposed" in leap.text and "Tuesday, February 29, 2028" in leap.text


def test_only_same_rite_and_matching_slot_are_duplicates(auth_client, service_factory):
    client, owner = auth_client
    service_factory(owner, 101, rite="Morning Prayer", service_date="2027-03-07")
    page = client.post(PATH, data=pattern(span="day", time=["08:00", "08:00"]))
    assert "2 to create" in page.text
    same = client.post(
        PATH,
        data=pattern(span="day", time=["08:00", "08:00"], location=["Nave", "Nave"]),
    )
    assert "1 to create" in same.text and "Earlier in this review" in same.text
    service_factory(owner, 102, service_date="2027-03-07")
    assert "0 to create" in client.post(PATH, data=pattern(span="day")).text


def test_long_schedule_reviews_whole_days_in_retryable_groups(app, auth_client):
    client, owner = auth_client
    first = client.post(PATH, data=pattern(end="2028-02-20"))
    assert "Group 1" in first.text and "100 proposed" in first.text
    data = {f"action_{i}": "skip" for i in range(99)}
    data.update(ticket=token(first), confirm="1")
    second = client.post(REVIEW, data=data)
    assert "Group 2" in second.text and "2 to create" in second.text
    assert "Sunday, February 20, 2028" in second.text
    assert (
        client.post(REVIEW, data=dict(ticket=token(second), confirm="1")).status_code
        == 302
    )
    replay = client.post(REVIEW, data=data)
    assert "0 to create" in replay.text and "Created · View service" in replay.text
    with app.app_context():
        assert (
            get_db()
            .execute("select count(*) from services where user_id=?", (owner,))
            .fetchone()[0]
            == 3
        )
