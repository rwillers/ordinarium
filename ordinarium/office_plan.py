"""Stable service placements and editable Daily Office preferences."""

from .offices import DAILY, MORNING, EVENING, COMPLINE
from . import compline

# IDs are permanent. Append new roles without renumbering existing placements.
TITLES = {
    "opening": "Opening sentence",
    "confession": "Confession of sin",
    "invitatory": "The Invitatory",
    "psalm": "The Psalms",
    "lesson_1": "First lesson",
    "canticle_1": "First canticle",
    "lesson_2": "Second lesson",
    "canticle_2": "Second canticle",
    "creed": "The Apostles’ Creed",
    "prayers": "The Prayers",
    "lords_prayer": "The Lord’s Prayer",
    "suffrages": "The Suffrages",
    "collect": "The Collect of the Day",
    "weekday_collect": "Collect for the day of the week",
    "mission": "A Prayer for Mission",
    "intercessions": "Intercessions and thanksgivings",
    "thanksgiving": "The General Thanksgiving",
    "chrysostom": "A Prayer of St. John Chrysostom",
    "dismissal": "The Dismissal",
    "sermon": "The Sermon",
}
ROLES = {
    rite: {f"text:{base+i}": role for i, role in enumerate(TITLES)}
    for rite, base in ((MORNING, 710000), (EVENING, 720000))
}


ROLES[COMPLINE] = {f"text:{730000+i}": role for i, role in enumerate(compline.TITLES)}


def role_title(rite, role):
    return (compline.TITLES if rite == COMPLINE else TITLES)[role]


def stock_rows(rite):
    return [
        dict(
            id=int(token[5:]),
            type="ordinarium",
            title=role_title(rite, role),
            detailed_title=None,
            text="",
            default_order=i + 1,
        )
        for i, (token, role) in enumerate(ROLES[rite].items())
    ]


def choice(label, *pairs, rites=DAILY):
    return dict(
        label=label,
        rites=set(rites),
        choices=[dict(value=k, label=v) for k, v in pairs],
    )


def field(label, placeholder):
    return dict(
        label=label,
        rites=set(DAILY),
        input_type="text",
        placeholder=placeholder,
        max_length=160,
    )


OPTIONS = {
    "office.versicles": choice(
        "Gloria Patri in the opening versicles",
        ("responsive", "Responsively"),
        ("unison", "Together · Glory be to the Father"),
        ("alternate", "Together · Glory to the Father"),
    ),
    "office.lessons": choice(
        "Lesson cycle", ("one-year", "One year"), ("two-year", "Two years")
    ),
    "office.distribution": choice(
        "In a two-year cycle",
        ("split", "One lesson per Office"),
        ("both", "Both lessons in this Office"),
    ),
    "office.psalms": choice(
        "Psalm cycle", ("60-day", "Sixty days"), ("30-day", "Traditional monthly cycle")
    ),
    "office.gloria": choice(
        "Gloria Patri", ("end", "After the last psalm"), ("each", "After each psalm")
    ),
    "office.psalm_selection": field("Choose other psalms or verses", "e.g. 31:1–6; 91"),
    "office.principal": choice(
        "Sunday Morning Prayer",
        ("regular", "Daily Office readings"),
        ("yes", "Principal Sunday service"),
        rites=(MORNING,),
    ),
    "office.holy_day": choice(
        "Other Holy Days",
        ("regular", "Daily Office readings"),
        ("yes", "Use Holy Day readings"),
    ),
    "office.pair": choice(
        "Sunday or Holy Day lessons",
        ("lesson_1,lesson_2", "First and second lessons"),
        ("lesson_1,gospel", "First lesson and Gospel"),
        ("lesson_2,gospel", "Second lesson and Gospel"),
    ),
    "office.short": choice(
        "First lesson",
        ("full", "Full reading"),
        ("short", "Shorter reading when appointed"),
    ),
    "office.first": field("Replace the first lesson", "e.g. Isaiah 40:1–11"),
    "office.second": field("Replace or add a second lesson", "e.g. John 1:1–14"),
    "office.sermon": choice(
        "Sermon",
        ("none", "No sermon"),
        ("lessons", "After the lessons"),
        ("prayers", "After the hymn or anthem"),
        ("end", "At the end"),
    ),
}
OPTIONS.update(compline.OPTIONS)
for key in ("office.first", "office.psalm_selection"):
    OPTIONS[key]["rites"].add(COMPLINE)

GROUPS = [
    ("Leading the Office", "officiant opening confession absolution"),
    (
        "Psalms and lessons",
        "psalms gloria psalm_selection lessons distribution short first second principal holy_day pair",
    ),
    (
        "Invitatory and canticles",
        "versicles praise invitatory antiphon evening_hymn canticle_1 canticle_2",
    ),
    ("Creed and prayers", "creed kyrie lords_prayer suffrages weekday_collect mission"),
    ("Sermon and conclusion", "sermon thanksgiving chrysostom alleluia dismissal"),
]


def groups(definitions):
    if "office.night_psalms" in definitions:
        return [
            (
                "Psalms and reading",
                [
                    "office.night_psalms",
                    "office.psalm_selection",
                    "office.night_reading",
                    "office.first",
                ],
            ),
            (
                "Prayers",
                [
                    "office.night_absolution",
                    "office.night_kyrie",
                    "office.night_father",
                    "office.night_collect",
                    "office.night_watch",
                ],
            ),
        ]
    return [
        (label, keys)
        for label, names in GROUPS
        if (
            keys := [
                f"office.{k}" for k in names.split() if f"office.{k}" in definitions
            ]
        )
    ]


def add_suggestions(definitions, rite, day, options):
    from .office_lectionary import appointments

    if rite == COMPLINE:
        definitions["office.first"]["label"] = "Other Scripture reference"
        definitions["office.night_father"][
            "hint"
        ] = "Short forms end at “deliver us from evil.”"
        definitions["office.psalm_selection"][
            "hint"
        ] = "Separate psalms with semicolons, as in 31:1–6; 91."
        return
    if rite not in DAILY:
        return
    definitions["office.distribution"][
        "hint"
    ] = "When divided, the first lesson is read in the morning and the second in the evening."
    definitions["office.holy_day"][
        "hint"
    ] = "Use the Holy Day readings only when they will not be read at the Eucharist."
    column = "morning" if rite == MORNING else "evening"
    row = appointments(
        day,
        column,
        lesson_cycle=options.get("office.lessons", "one-year"),
        psalm_cycle=options.get("office.psalms", "60-day"),
        split=options.get("office.distribution") != "both",
    )
    psalm = definitions["office.psalm_selection"]
    psalm["hint"] = (
        "Use a semicolon between a verse range and another psalm, as in 31:1–6; 91."
    )
    psalm["suggestions"] = list(dict.fromkeys([*row["psalms"], *row["psalm_options"]]))
    if day.day == 31 and options.get("office.psalms") == "30-day":
        psalm["hint"] = "Choose from the Songs of Ascents, Psalms 120–134."
    first = definitions["office.first"]
    first["suggestions"] = row["lessons"][:1]
    if row["alternate_first"]:
        first["hint"] = (
            f'Instead of the Apocrypha, divide {row["alternate_first"]} between the two Offices. Enter this Office’s portion here.'
        )
    if row["abbreviation"]:
        first["suggestions"].append(row["abbreviation"])
        definitions["office.short"]["hint"] = "Shorter reading · " + row["abbreviation"]


def retain_positions(rite, order, disabled, old_order, old_disabled):
    """A collapsed option can hide a placement completely from the Plan form."""
    stock = ROLES[rite]
    previous = list(dict.fromkeys([*old_order, *stock]))
    visible = set(order)
    for index, token in enumerate(previous):
        if token in visible or token not in stock:
            continue
        # Restore contiguous hidden blocks immediately before their next neighbour.
        following = next((t for t in previous[index + 1 :] if t in visible), None)
        order.insert(order.index(following) if following else len(order), token)
        if token in old_disabled and token not in disabled:
            disabled.append(token)
