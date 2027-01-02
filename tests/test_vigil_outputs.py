import pytest
from ordinarium.special import AST, choices
from ordinarium.editions import resolve_edition
from ordinarium.vigil_lessons import selection, sequence
from ordinarium.db import get_db


@pytest.mark.parametrize(
    "value", ["5,1", "1,2,3", "5,5,4", "1,5,13", "1,5,09", "1,5,9,", "5,1,2,3,4,5", []]
)
def test_order_guard(value):
    with pytest.raises(ValueError):
        selection({"special.lessons": value})


def test_group_identity():
    options = {
        "special.lessons": "12,5,1",
        "special.response_1": "3",
        "special.alternate": "yes",
    }
    groups = sequence(options)
    assert [key for key, *_ in groups] == [
        "lessons",
        "lesson_12",
        "lesson_5",
        "lesson_1",
    ]
    assert "unchangeable power" in groups[1][2]
    assert "Song of Moses" in groups[2][2]
    assert "Canticle 10" in groups[3][2] and "wonderfully created" in groups[3][2]
    assert all("Silence" in row[2] for row in groups[1:])


@pytest.mark.parametrize(
    "day,clock,invalid",
    [("2027-03-27", "21:00", "09:00"), ("2027-03-28", "04:00", "19:00")],
)
def test_vigil_civil_day(auth_client, app, day, clock, invalid):
    client, owner = auth_client
    assert set(choices("2027-03-27")) == {"saturday", "vigil"}
    data = dict(service_date=day, rite="special:vigil", zone="America/New_York")
    assert client.post("/services", data=dict(data, time=invalid)).status_code == 400
    created = client.post("/services", data=dict(data, time=clock))
    assert created.status_code == 302
    with app.app_context():
        sid, civil, handle, season = (
            get_db()
            .execute(
                "select id,service_date,observance_handle,season from services where user_id=?",
                (owner,),
            )
            .fetchone()
        )
        assert (civil, handle, season) == (day, "EasterEve", "Easter")
    route = f"/service/{sid}"
    for order, code in [("1,3,9", 400), ("9,5,2", 200)]:
        assert (
            client.post(
                route + "/service-options",
                json={"option_values": {"special.lessons": order}},
            ).status_code
            == code
        )
    with app.app_context():
        rows = resolve_edition(sid, owner, "word", audience="reader")["context"][
            "ordinaries"
        ]
        assert [row["token"] for row in rows[:3]] == [
            f"special:vigil:lesson_{n}" for n in [9, 5, 2]
        ]
        assert len(rows) == 5
        assert "Romans 6:3–11" in rows[3]["text"]
        assert "Matthew 28:1–10" in rows[4]["text"]
    assert (
        client.patch(
            route,
            data=dict(
                autosave=1,
                service_date="2027-03-28" if day.endswith("27") else "2027-03-27",
            ),
        ).status_code
        == 400
    )


def test_lay_dismissal_and_precise_choice(app, auth_client, service_factory):
    _, owner = auth_client
    service_factory(
        owner,
        841,
        rite=AST,
        service_date="2027-03-27",
        season="Easter",
        observance_handle="EasterEve",
        service_option_values={
            "special.rite": "vigil",
            "special.vigil_leader": "lay",
            "dismissal.form": "let_us_bless",
            "prayers.form": "rat",
        },
    )
    with app.app_context():
        edition = resolve_edition(841, owner, "share")
        assert not edition["blocked"]
        prayer = next(
            r["text"]
            for r in edition["context"]["ordinaries"]
            if r["token"] == "text:1275"
        )
        assert (
            "hear our prayer" in prayer.lower()
            and "Celebrant" not in prayer
            and "Exhortation" not in prayer
        )
        text = edition["context"]["ordinaries"][-1]["text"]
        assert "Let us bless the Lord. Alleluia, alleluia." in text
        assert "go forth" not in text and "Deacon" not in text


@pytest.mark.parametrize(
    "day,clock", [("2027-03-27", "12:00"), ("2027-03-28", "11:59")]
)
def test_daytime_vigil_rejected(day, clock):
    from ordinarium.triduum import validate_time

    with pytest.raises(ValueError):
        validate_time("vigil", {"time": clock}, day)
