from datetime import date, timedelta

import pytest

from ordinarium.office_canticles import OPTIONS, canticle, canticle_texts
from ordinarium.offices import MORNING, EVENING

EASTER = date(2027, 3, 28)


def test_invitatory_exceptions():
    for offset in range(7):
        morning = canticle_texts(
            MORNING, EASTER + timedelta(days=offset), {"office.invitatory": "jubilate"}
        )
        assert "Pascha Nostrum" in morning["invitatory"]
        assert "adore him" not in morning["invitatory"]
    for offset in (-46, -25, -7, -3, -1):
        morning = canticle_texts(
            MORNING,
            EASTER + timedelta(days=offset),
            {"office.invitatory": "venite_short", "office.praise": "alleluia"},
        )
        assert "harden not your hearts" in morning["invitatory"]
        assert "Alleluia" not in morning["invitatory"]
        assert "Benedictus es, Domine" in morning["canticle_1"]
    bright = canticle_texts(
        MORNING,
        EASTER + timedelta(days=7),
        {"office.invitatory": "venite_short", "office.praise": "alleluia"},
    )
    assert "harden not your hearts" not in bright["invitatory"]
    assert "The Lord is risen indeed" in bright["invitatory"]
    assert "Te Deum" in bright["canticle_1"]
    assert "Song of Zechariah" in bright["canticle_2"]


@pytest.mark.parametrize(
    "offset,phrase",
    [
        (38, "risen indeed"),
        (39, "ascended into heaven"),
        (48, "ascended into heaven"),
        (49, "renews the face"),
        (56, "one God"),
    ],
)
def test_movable_antiphon_boundaries(offset, phrase):
    assert (
        canticle_texts(MORNING, EASTER + timedelta(days=offset), {})[
            "invitatory"
        ].count(phrase)
        == 2
    )


@pytest.mark.parametrize(
    "day,phrase",
    [
        ((2, 2), "Word was made flesh"),
        ((8, 6), "shown forth his glory"),
        ((11, 1), "glorious in his saints"),
        ((12, 25), "Unto us a child"),
        ((12, 1), "now draws near"),
        ((12, 27), "glorious in his saints"),
    ],
)
def test_fixed_antiphons(app, day, phrase):
    with app.app_context():
        morning = canticle_texts(MORNING, date(2027, *day), {})
        assert morning["invitatory"].count(phrase) == 2


def test_evening_and_supplemental_choices():
    evening = canticle_texts(EVENING, EASTER, {})
    assert "Phos Hilaron" in evening["invitatory"]
    assert "Magnificat" in evening["canticle_1"]
    assert "Nunc Dimittis" in evening["canticle_2"]
    assert (
        "Phos Hilaron"
        not in canticle_texts(EVENING, EASTER, {"office.evening_hymn": "omit"})[
            "invitatory"
        ]
    )
    assert "Save your people" not in canticle("te_deum_short")
    for choice in OPTIONS["office.canticle_1"]["choices"][1:]:
        key = choice["value"]
        value = canticle_texts(EVENING, EASTER, {"office.canticle_1": key})
        assert value["canticle_1"] == canticle(key)
        assert len(value["canticle_1"]) > 200
