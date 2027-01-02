"""Morning and Evening Prayer directions, fifth printing pp. 11–31 and 41–56."""

from datetime import date, timedelta

import pytest

from ordinarium.liturgical_dates import easter_date
from ordinarium.offices import DAILY, MORNING, EVENING
from ordinarium.office_prayers import OPTIONS, prayer_texts

EASTER = easter_date(2027)


@pytest.mark.parametrize("rite", DAILY)
def test_defaults_and_confession_by_ministry(rite):
    defaults = {
        key: definition["choices"][0]["value"]
        for key, definition in OPTIONS.items()
        if rite in definition["rites"]
    }
    prayers = prayer_texts(rite, EASTER, defaults)
    assert prayers == prayer_texts(rite, EASTER, {})
    assert all(prayers.values())
    for role in ("lay", "deacon"):
        text = prayer_texts(
            rite, EASTER, {"office.officiant": role, "office.absolution": "short"}
        )["confession"]
        assert "Grant to your faithful people" in text
        assert "grant you absolution" not in text
        assert "The Priest alone" not in text
    priest = {"office.officiant": "priest"}
    assert "He pardons and absolves" in prayer_texts(rite, EASTER, priest)["confession"]
    assert (
        "grant you absolution"
        in prayer_texts(rite, EASTER, {**priest, "office.absolution": "short"})[
            "confession"
        ]
    )
    assert not prayer_texts(rite, EASTER, {"office.confession": "omit"})["confession"]


@pytest.mark.parametrize("rite", DAILY)
def test_rotations_and_endings(rite):
    rotation = [
        prayer_texts(rite, EASTER + timedelta(days=i), {})["weekday_collect"]
        for i in range(7)
    ]
    assert len(set(rotation)) == 7
    assert all(text[0].isupper() and text.endswith("**Amen.**") for text in rotation)
    traditional = prayer_texts(rite, EASTER, {"office.weekday_collect": "traditional"})
    assert traditional["weekday_collect"] == "\n\n".join(
        rotation[2:4] if rite == MORNING else rotation[1:3]
    )
    assert (
        len(
            {
                prayer_texts(rite, EASTER, {"office.mission": i})["mission"]
                for i in ("first", "second", "third")
            }
        )
        == 3
    )
    litany = prayer_texts(rite, EASTER, {"office.mission": "litany"})
    assert "Great Litany" in litany["intercessions"]
    assert not any(
        litany[key] for key in ("mission", "thanksgiving", "chrysostom", "dismissal")
    )
    assert "Alleluia" in traditional["dismissal"]
    assert (
        "Alleluia" in prayer_texts(rite, EASTER + timedelta(days=49), {})["dismissal"]
    )
    assert (
        "Alleluia"
        not in prayer_texts(rite, EASTER + timedelta(days=50), {})["dismissal"]
    )


def test_opening_references_and_alternate_suffrages():
    for days, morning, evening in [
        (-3, "Lamentations 1:12", "Isaiah 53:6"),
        (0, "Colossians 3:1", "1 Corinthians 15:57"),
        (39, "Hebrews 4:14, 16", "Hebrews 9:24"),
        (49, "Acts 1:8", "Revelation 22:17"),
        (56, "Revelation 4:8", "Isaiah 6:3"),
    ]:
        day = EASTER + timedelta(days=days)
        assert prayer_texts(MORNING, day, {})["opening"] == morning
        assert prayer_texts(EVENING, day, {})["opening"] == evening
    evening = prayer_texts(EVENING, EASTER, {"office.suffrages": "second"})
    assert evening["suffrages"].count("We entreat you, O Lord.") == 6
    assert "___" not in evening["suffrages"]


def test_settings_only_offer_applicable_prayers():
    from ordinarium.office_plan import groups
    from ordinarium.service_option_registry import (
        get_service_option_definitions_for_rite,
        is_valid_service_option_value,
    )

    for rite in DAILY:
        definitions = get_service_option_definitions_for_rite(rite)
        grouped = {key for _, keys in groups(definitions) for key in keys}
        assert all(k in grouped for k in OPTIONS if rite in OPTIONS[k]["rites"])
        labels = [item["label"] for item in definitions["office.opening"]["choices"]]
        assert ("John 4:23" in labels) == (rite == MORNING)
        assert is_valid_service_option_value(rite, "office.opening", "7") == (
            rite == MORNING
        )
        assert ("office.suffrages" in definitions) == (rite == EVENING)
        assert (
            "Keep watch" in definitions["office.mission"]["choices"][1]["label"]
        ) == (rite == EVENING)
