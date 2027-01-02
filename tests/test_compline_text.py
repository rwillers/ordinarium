"""Compline, fifth printing pp. 57–65."""

from datetime import date, timedelta

import pytest

from ordinarium.compline import OPTIONS, TITLES, compline_readings, compline_texts
from ordinarium.liturgical_dates import easter_date
from ordinarium.offices import COMPLINE
from ordinarium.psalter import portions

EASTER = easter_date(2027)


def test_compline_has_its_own_reading_and_psalm_menu():
    default = {key: option["choices"][0]["value"] for key, option in OPTIONS.items()}
    assert all(option["rites"] == {COMPLINE} for option in OPTIONS.values())
    refs = compline_readings(EASTER, {})
    assert list(portions(refs["psalm"])) == ["4", "31", "91", "134"]
    assert portions(refs["psalm"])["31"] == [1, 2, 3, 4, 5, 6]
    assert refs["lesson_1"] == "Jeremiah 14:9"
    assert refs == compline_readings(date(2028, 2, 29), default)
    assert refs == compline_readings(
        EASTER, {"office.lessons": "two-year", "office.psalms": "30-day"}
    )
    texts = compline_texts(EASTER, {})
    assert texts == compline_texts(EASTER, default)
    assert set(TITLES) == set(texts) | set(refs)
    assert all(texts.values())
    choices = OPTIONS["office.night_reading"]["choices"]
    assert len(choices) == 11
    for choice in choices:
        ref = choice["value"]
        assert compline_readings(EASTER, {"office.night_reading": ref}) == dict(
            refs, lesson_1=ref
        )
    assert (
        compline_readings(EASTER, {"office.night_psalms": "31:1-6"})["psalm"]
        == "31:1-6"
    )
    with pytest.raises(ValueError):
        compline_readings(EASTER, {"office.night_reading": "unlisted"})


@pytest.mark.parametrize(
    "offset,opening,easter",
    [
        (-47, True, False),
        (-46, False, False),
        (-1, False, False),
        (0, True, True),
        (39, True, True),
        (49, True, True),
        (50, True, False),
    ],
)
def test_compline_antiphons(offset, opening, easter):
    texts = compline_texts(EASTER + timedelta(days=offset), {})
    assert ("Alleluia." in texts["invitatory"]) == opening
    song = texts["nunc_dimittis"]
    assert song.count("Guide us waking") == 2
    assert song.count("Alleluia, alleluia, alleluia.") == (2 if easter else 0)
    assert (
        song.index("Guide us waking")
        < song.index("Lord, now let your servant")
        < song.rindex("Guide us waking")
    )


def test_compline_saturday_collect_and_optional_prayers():
    saturday = EASTER - timedelta(days=1)
    assert "Paschal mystery" in compline_texts(saturday, {})["collect"]
    assert "Visit this place" in compline_texts(EASTER, {})["collect"]
    options = {"office.night_collect": "all", "office.night_watch": "omit"}
    assert compline_texts(saturday, options)["collect"].count("Amen.") == 5
    assert compline_texts(EASTER, options)["collect"].count("Amen.") == 4
    assert not compline_texts(EASTER, options)["watch"]
    assert (
        "unfailing providence"
        in compline_texts(EASTER, {"office.night_watch": "providence"})["watch"]
    )
    assert "pronounce absolution" not in compline_texts(EASTER, {})["confession"]
    assert (
        "A Bishop or Priest, if present"
        in compline_texts(EASTER, {"office.night_absolution": "absolution"})[
            "confession"
        ]
    )


@pytest.mark.parametrize("form", ["traditional", "contemporary"])
def test_compline_short_lords_prayer(form):
    short = compline_texts(EASTER, {"office.night_father": form + "_short"})[
        "lords_prayer"
    ]
    full = compline_texts(EASTER, {"office.night_father": form})["lords_prayer"]
    assert short.endswith("deliver us from evil. Amen.**")
    assert "kingdom," not in short
    assert "kingdom," in full


def test_multiple_selected_collects():
    selected = {"office.night_collect": ["visit", "lighten", "saturday"]}
    assert compline_texts(EASTER, selected)["collect"].count("Amen.") == 2
    assert (
        compline_texts(EASTER - timedelta(days=1), selected)["collect"].count("Amen.")
        == 3
    )
