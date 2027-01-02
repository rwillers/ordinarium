"""2019 BCP (fifth printing), pp. 734–763. References only.

office_lectionary.csv transcribes each Office from pp. 738–763, including
Feb 29, and the proper tables on pp. 740, 744–745 (E = days from Easter).
Book names are expanded, the dagger column is kept separately, terminal
'v' is removed from New Coverdale verse ranges and the punctuation of
Luke 23:26-49 is corrected on pp. 750 and 763. A double dagger marks the
earliest *possible* date of a feast and has no effect on the calendar.
"""

import csv
from datetime import date
from functools import lru_cache
from pathlib import Path

from .liturgical_dates import easter_date

# Printed p. 735. The 31st has no fixed appointment. Start with one
# editable Song of Ascents per Office, and offer all fifteen.
_MONTHLY = {
    1: ("1, 2, 3, 4, 5", "6, 7, 8"),
    2: ("9, 10, 11", "12, 13, 14"),
    3: ("15, 16, 17", "18"),
    4: ("19, 20, 21", "22, 23"),
    5: ("24, 25, 26", "27, 28, 29"),
    6: ("30, 31", "32, 33, 34"),
    7: ("35, 36", "37"),
    8: ("38, 39, 40", "41, 42, 43"),
    9: ("44, 45, 46", "47, 48, 49"),
    10: ("50, 51, 52", "53, 54, 55"),
    11: ("56, 57, 58", "59, 60, 61"),
    12: ("62, 63, 64", "65, 66, 67"),
    13: ("68", "69, 70"),
    14: ("71, 72", "73, 74"),
    15: ("75, 76, 77", "78"),
    16: ("79, 80, 81", "82, 83, 84, 85"),
    17: ("86, 87, 88", "89"),
    18: ("90, 91, 92", "93, 94"),
    19: ("95, 96, 97", "98, 99, 100, 101"),
    20: ("102, 103", "104"),
    21: ("105", "106"),
    22: ("107", "108, 109"),
    23: ("110, 111, 112, 113", "114, 115"),
    24: ("116, 117, 118", "119:1-32"),
    25: ("119:33-72", "119:73-104"),
    26: ("119:105-144", "119:145-176"),
    27: ("120, 121, 122, 123, 124, 125", "126, 127, 128, 129, 130, 131"),
    28: ("132, 133, 134, 135", "136, 137, 138"),
    29: ("139, 140", "141, 142, 143"),
    30: ("144, 145, 146", "147, 148, 149, 150"),
    31: ("121", "134"),
}
_FESTAL_PSALMS = {"01-06", "02-02", "03-25", "08-06", "11-01", "12-25"}
_APOCRYPHA = (
    "Baruch ",
    "Susanna",
    "1 Maccabees ",
    "2 Maccabees ",
    "Judith ",
    "Ecclesiasticus ",
    "Wisdom of Solomon ",
)


@lru_cache(maxsize=1)
def _tables():
    with Path(__file__).with_suffix(".csv").open(
        encoding="utf-8", newline=""
    ) as stream:
        return {(row["date"], row["office"]): row for row in csv.DictReader(stream)}


def appointments(
    day: date,
    office: str,
    *,
    lesson_cycle="one-year",
    psalm_cycle="60-day",
    split=True,
):
    """Resolve a civil date for Morning or Evening Prayer, never Compline.

    Two-year mode uses one daily pair. The editable split defaults to the
    first lesson in the morning and the second in the evening. Psalms always
    follow the actual Office. Sunday and Holy Day substitutions are
    handled in offices.readings, where observance choices are available.
    """
    if office not in ("morning", "evening"):
        raise ValueError("Choose Morning Prayer or Evening Prayer.")
    if lesson_cycle not in ("one-year", "two-year"):
        raise ValueError("Choose the one-year or two-year lectionary.")
    if psalm_cycle not in ("30-day", "60-day"):
        raise ValueError("Choose the monthly or sixty-day psalter.")

    rows = _tables()
    key = f"E{(day - easter_date(day.year)).days:+d}"
    if (key, office) not in rows:
        key = day.strftime("%m-%d")
    psalm_row = rows[key, office]
    column = office
    if lesson_cycle == "two-year":
        column = "morning" if day.year % 2 else "evening"
    lesson_row = rows[key, column]
    lessons = [lesson_row["first"], lesson_row["second"]]
    if lesson_cycle == "two-year" and split:
        lessons = [lessons[int(office == "evening")]]
    first_included = lesson_row["first"] == lessons[0]
    short = lesson_row["short_verses"] if first_included else ""
    is_apocrypha = first_included and lessons[0].startswith(_APOCRYPHA)
    other_column = "evening" if column == "morning" else "morning"
    alternate = rows[key, other_column]["first"] if is_apocrypha else None

    psalms = psalm_row["psalms"].split(", ")
    options = [psalm_row["alternative"]] if psalm_row["alternative"] else []
    psalm_page = int(psalm_row["page"])
    if psalm_cycle == "30-day":
        # Keep monthly psalms by default, with festal alternatives (p. 734).
        options = (
            psalms + options if key.startswith("E") or key in _FESTAL_PSALMS else []
        )
        if day.day == 31:
            options.extend(str(n) for n in range(120, 135))
        psalms = _MONTHLY[day.day][int(office == "evening")].split(", ")
        psalm_page = 735

    return {
        "lessons": lessons,
        "psalms": psalms,
        "psalm_options": options,
        "abbreviation": f"{lessons[0]}:{short}" if short else None,
        "apocrypha": is_apocrypha,
        "alternate_first": alternate,
        "feast": psalm_row["feast"] or None,
        "lesson_page": int(lesson_row["page"]),
        "psalm_page": psalm_page,
    }
