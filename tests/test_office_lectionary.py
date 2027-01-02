from datetime import date, timedelta
import re

import pytest

from ordinarium.office_lectionary import appointments, _tables


def test_complete_tables():
    rows = _tables()
    assert len(rows) == 2 * (366 + 7)
    assert sum(bool(row["short_verses"]) for row in rows.values()) == 181
    for offset in range(366):
        day = date(2024, 1, 1) + timedelta(days=offset)
        for office in ("morning", "evening"):
            row = rows[day.strftime("%m-%d"), office]
            assert row["first"] and row["second"]
            for psalm in row["psalms"].split(", "):
                assert re.fullmatch(r"\d+(?::\d+-\d+)?", psalm)
                assert 1 <= int(psalm.split(":")[0]) <= 150


@pytest.mark.parametrize(
    "offset,name,mp,ep",
    [
        (-46, "Ash Wednesday", "38", "6, 32"),
        (-3, "Maundy Thursday", "41", "142, 143"),
        (-2, "Good Friday", "40", "102"),
        (-1, "Holy Saturday", "88", "91"),
        (0, "Easter Day", "118", "111, 113, 114"),
        (39, "Ascension", "8, 47", "21, 24"),
        (49, "Pentecost", "48", "145"),
    ],
)
def test_movable_feasts(offset, name, mp, ep):
    for easter in (date(2024, 3, 31), date(2025, 4, 20)):
        day = easter + timedelta(days=offset)
        for office, psalms in (("morning", mp), ("evening", ep)):
            result = appointments(day, office)
            assert result["feast"] == name
            assert result["psalms"] == psalms.split(", ")
            assert len(result["lessons"]) == 2
    assert appointments(date(2025, 2, 4), "morning")["feast"] is None


def test_leap_day_and_two_year_distribution():
    day = date(2024, 2, 29)
    assert appointments(day, "morning")["lessons"] == ["2 Kings 2", "Luke 24:44-53"]
    morning = appointments(day, "morning", lesson_cycle="two-year")
    assert morning["lessons"] == ["Joel 2"]
    assert morning["abbreviation"] == "Joel 2:1-2,12-32"
    assert morning["psalms"] == ["90"]
    assert (morning["lesson_page"], morning["psalm_page"]) == (741, 740)
    evening = appointments(day, "evening", lesson_cycle="two-year")
    assert evening["lessons"] == ["2 Peter 3"]
    assert not evening["abbreviation"]
    assert evening["psalms"] == ["104"]
    assert appointments(
        date(2025, 1, 1), "evening", lesson_cycle="two-year", split=False
    )["lessons"] == ["Genesis 1", "John 1:1-28"]


def test_apocrypha_and_monthly_options():
    day = date(2025, 12, 31)
    result = appointments(day, "morning", psalm_cycle="30-day")
    assert result["apocrypha"] and result["alternate_first"] == "Song of Songs 8"
    assert result["psalm_options"] == list(map(str, range(120, 135)))
    assert result["psalms"][0] in result["psalm_options"]
    christmas = appointments(date(2025, 12, 25), "morning", psalm_cycle="30-day")
    assert christmas["psalms"] == ["119:33-72"]
    assert christmas["psalm_options"] == ["19", "45"]
    with pytest.raises(ValueError):
        appointments(day, "compline")
