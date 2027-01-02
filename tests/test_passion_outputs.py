import pytest
from ordinarium.special import AST
from ordinarium.editions import resolve_edition
from ordinarium.passion import appointments


@pytest.mark.parametrize(
    "day,entry,passage,cue",
    [
        ("2026-03-29", "Matthew 21:1–11", "Matthew 27:1–54", "Matthew 27:33"),
        ("2027-03-21", "Mark 11:1–11a", "Mark 15:1–39", "Mark 15:22"),
        ("2028-04-09", "Luke 19:28–40", "Luke 23:1–49", "Luke 23:33"),
    ],
)
def test_palm_readers(app, auth_client, service_factory, day, entry, passage, cue):
    client, owner = auth_client
    options = {
        "special.rite": "palm",
        "special.passion": "short",
        "special.readers": "parts",
        "special.narrator": "Alex",
        "special.jesus": "Sam",
    }
    service_factory(
        owner,
        837,
        rite=AST,
        service_date=day,
        season="Holy Week",
        observance_handle="PalmSunday",
        service_option_values=options,
    )
    with app.app_context():
        for audience in ("reader", "celebrant", "bulletin"):
            rows = resolve_edition(837, owner, "word", audience=audience)["context"][
                "ordinaries"
            ]
            assert sum(entry in r["text"] for r in rows) == 1
            passion = next(r["text"] for r in rows if r["token"].endswith(":passion"))
            for expected in (passage, cue, "Alex", "Sam", "Congregation"):
                assert expected in passion
            assert "Praise to you" not in passion
    path = "/service/837"
    assert (
        client.post(
            path + "/lesson-passage",
            data={
                "lesson_key": "procession_gospel",
                "lesson_mode": "omit",
                "source": "NRSV",
            },
        ).status_code
        == 400
    )
    assert (
        client.post(
            path + "/service-options",
            json={"option_values": {"special.narrator": "{{7*7}}"}},
        ).status_code
        == 400
    )


def test_palm_date_summary(auth_client):
    client, _ = auth_client
    page = client.post(
        "/services/review-dates",
        data=dict(service_date="2027-03-21", rite="special:palm", inline="1"),
    ).text
    for value in ("Mark 11:1–11a", "Psalm 22:1–22", "Mark 14:32–15:47"):
        assert value in page
