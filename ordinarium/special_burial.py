"""Burial of the Dead, 2019 BCP fifth printing, pp. 247–266.

Liturgical text © Anglican Church in North America. Scripture anthems are
identified by page and citation. No calendar lessons enter the Burial Office.
"""

from . import burial_prayers as prayers
from .office_canticles import canticle
from .office_prayers import CONTEMPORARY, CREED, SALUTATION, TRADITIONAL

_PREFIX = "special.burial_"
_OFFICE = {"before", "after", "office"}
_COMMITTAL = {"before", "after", "committal", "delayed"}
_INCLUDE = {"no": "Omit", "yes": "Include"}
_READINGS = {
    "lesson_1": (
        "Isaiah 25:6–9",
        "Isaiah 61:1–3",
        "Lamentations 3:22–26, 31–33",
        "Wisdom 3:1–5, 9",
        "Job 19:21–27a",
    ),
    "psalm": tuple(
        "Psalm " + number
        for number in ("121", "39", "42:1–7", "46", "90:1–12", "130", "139:1–11")
    ),
    "lesson_2": (
        "Romans 8:14–19, 34–39",
        "1 Corinthians 15:20–26, 35–38, 42–44, 53–58",
        "2 Corinthians 4:16–5:9",
        "1 John 3:1–2",
        "Revelation 7:9–17",
        "Revelation 21:2–7",
    ),
    "second_psalm": ("Psalm 23", "Psalm 27", "Psalm 106:1–5", "Psalm 116"),
    "gospel": (
        "John 11:21–27",
        "John 5:24–27",
        "John 6:37–40",
        "John 10:11–16",
        "John 14:1–6",
    ),
}
# The recommended Psalm for a child follows the Epistle (pp. 248, 251).
_CHILD_READINGS = {
    "lesson_1": _READINGS["lesson_1"][2],
    "psalm": "",
    "lesson_2": "1 John 3:1–2",
    "second_psalm": "Psalm 23",
    "gospel": "John 6:37–40",
}


def _choices(role):
    return {
        "auto": "Use the service selection",
        **{ref: ref for ref in _READINGS[role]},
        "omit": "Omit",
    }


_SETTINGS = {
    "Order of service": {
        "plan": (
            "Service to plan",
            {
                "after": "Burial Office, then Committal",
                "before": "Committal, then Burial Office",
                "office": "Burial Office only",
                "reception": "Reception of the Body only",
                "committal": "Committal only",
                "delayed": "Delayed Committal",
            },
        ),
        "leader": (
            "Officiant",
            {
                "priest": "Priest",
                "bishop": "Bishop",
                "deacon": "Deacon",
                "lay": "Lay reader",
            },
        ),
        "age": (
            "Prayers and readings",
            {"adult": "For an adult", "child": "For a child"},
        ),
        "wording": (
            "Wording in the prayers",
            {"brother": "Brother (he, him)", "sister": "Sister (she, her)"},
        ),
        "communion": ("Holy Communion", _INCLUDE),
        "body": (
            "Body present at the Burial Office?",
            {"yes": "Yes", "no": "No"},
        ),
        "reception": ("Reception of the Body at the church door", _INCLUDE),
    },
    "Burial Office": {
        "opening": (
            "Procession",
            {"anthems": "Prayer Book anthems", "hymn": "Hymn, psalm or other anthem"},
        ),
        "mourners": ("Additional prayer for those who mourn", _INCLUDE),
        "lesson_1": ("First lesson", _choices("lesson_1")),
        "psalm": ("Psalm after the first lesson", _choices("psalm")),
        "lesson_2": ("Epistle", _choices("lesson_2")),
        "second_psalm": ("Psalm after the Epistle", _choices("second_psalm")),
        "gospel": ("Gospel", _choices("gospel")),
        "departure": (
            "As the body leaves the church",
            {
                "none": "Omit",
                "anthems": "Prayer Book anthems",
                "hymn": "Hymn",
                "benedictus": "Benedictus",
                "nunc_dimittis": "Nunc Dimittis",
                "pascha": "Pascha Nostrum",
            },
        ),
    },
    "Committal": {
        "delayed_lesson": (
            "Lesson with short homily",
            {
                "none": "Omit",
                **{
                    ref: ref
                    for role in ("lesson_1", "lesson_2", "gospel")
                    for ref in _READINGS[role]
                },
            },
        ),
        "anthem": (
            "Opening anthem",
            {
                "none": "Omit",
                "man": "Man born of woman…",
                "father": "All that the Father gives me…",
            },
        ),
        "place": (
            "Place of committal",
            {
                "ground": "In the ground",
                "deep": "At sea",
                "resting": "Other resting place",
                "fire": "At cremation",
            },
        ),
        "grave": ("Blessing of the grave", _INCLUDE),
        "form": (
            "Words of committal",
            {
                "hope": "In sure and certain hope…",
                "alternative": "Forasmuch as it has pleased…",
            },
        ),
        "prayer": (
            "Additional prayer",
            {
                "none": "Omit",
                "departed": "For the faithful departed",
                "saints": "For the examples of the saints",
                "likeness": "To follow Christ in faith",
                "love": "For those we love",
                "mercy": "For resurrection to life",
                "bereaved": "For the bereaved",
                "comfort": "For comfort",
                "days": "For the days of our life",
                "veteran": "For a veteran of the armed forces",
            },
        ),
        "rest": ("Rest eternal grant…", _INCLUDE),
        "blessing": ("Blessing at the Committal", {"yes": "Include", "no": "Omit"}),
    },
    "The Lord’s Prayer": {
        "lords_prayer": (
            "Form of the Lord’s Prayer outside Communion",
            {
                "traditional": "Our Father, who art…",
                "contemporary": "Our Father in heaven…",
            },
        ),
    },
}
OPTIONS = {
    _PREFIX + key: definition
    for group in _SETTINGS.values()
    for key, definition in group.items()
}
GROUPS = [
    (title, [_PREFIX + key for key in group]) for title, group in _SETTINGS.items()
]


def _settings(options):
    return {
        key.removeprefix(_PREFIX): options.get(key, next(iter(values)))
        for key, (_, values) in OPTIONS.items()
    }


def uses_communion(options):
    s = _settings(options)
    return (
        s["plan"] in _OFFICE
        and s["leader"] in ("priest", "bishop")
        and s["communion"] == "yes"
    )


def _present(s):
    return s["plan"] in ("after", "office") and s["body"] == "yes"


def visible(options):
    s = _settings(options)
    plan = s["plan"]
    priest = s["leader"] in ("priest", "bishop")
    keys = {"plan", "wording"}
    if plan != "reception":
        keys.add("leader")
    if plan in _OFFICE:
        keys.update(_SETTINGS["Burial Office"])
        keys.add("age")
        if priest:
            keys.add("communion")
        if plan != "before":
            keys.add("body")
        if _present(s):
            keys.add("reception")
        else:
            keys.remove("departure")
        if s["lesson_1"] == "omit":
            keys.remove("psalm")
        if s["lesson_2"] == "omit":
            keys.remove("second_psalm")
    if plan in _COMMITTAL:
        keys.update(("anthem", "place", "prayer", "rest"))
        if plan == "delayed":
            keys.add("delayed_lesson")
        if s["place"] != "fire":
            keys.add("form")
            if s["form"] == "alternative":
                keys.add("age")
        if priest:
            keys.add("blessing")
            if s["place"] == "ground":
                keys.add("grave")
    if plan in _COMMITTAL or (plan in _OFFICE and not uses_communion(options)):
        keys.add("lords_prayer")
    return {_PREFIX + key for key in keys}


def _lessons(s):
    if s["plan"] not in _OFFICE:
        return dict.fromkeys(_READINGS, "")
    readings = {}
    for role, choices in _READINGS.items():
        reference = s[role]
        if reference == "auto":
            if s["age"] == "child":
                reference = _CHILD_READINGS[role]
            else:
                reference = "" if role == "second_psalm" else choices[0]
        readings[role] = "" if reference == "omit" else reference
    if not readings["lesson_1"]:
        readings["psalm"] = ""
    if not readings["lesson_2"]:
        readings["second_psalm"] = ""
    return readings


def automatic_readings(options):
    age = _settings(options)["age"]
    return {
        _PREFIX + k: ("Automatic · " + (v or "Omit"))
        for k, v in _lessons(_settings({_PREFIX + "age": age})).items()
    }


def appointments(options):
    refs = _lessons(_settings(options))
    # Only one stock Psalm slot exists. A second psalm gets its own row.
    after_epistle = refs.pop("second_psalm")
    if not refs["psalm"]:
        refs["psalm"] = after_epistle
    return refs


def validate(options):
    for key, (label, choices) in OPTIONS.items():
        if key in options and (
            not isinstance(options[key], str) or options[key] not in choices
        ):
            raise ValueError(f"Check your selection for {label}.")
    s = _settings(options)
    if s["plan"] not in _OFFICE:
        return
    if s["communion"] == "yes" and not uses_communion(options):
        raise ValueError("A priest or bishop must preside at Holy Communion.")
    if uses_communion(options) and s["gospel"] == "omit":
        raise ValueError("Choose a Gospel to conclude the lessons at Holy Communion.")
    if all(s[key] == "omit" for key in ("lesson_1", "lesson_2", "gospel")):
        raise ValueError("Choose at least one lesson for the Burial Office.")


def _wording(text, s):
    sister = s["wording"] == "sister"
    words = {"he": "she", "his": "her", "him": "her", "brother": "sister"}
    for key, value in words.items():
        text = text.replace("{" + key + "}", value if sister else key)
    return text


def _lords_prayer(s):
    text = CONTEMPORARY if s["lords_prayer"] == "contemporary" else TRADITIONAL
    return "*Officiant and People*\n\n**" + text.replace("\n", "  \n") + "**"


def _office(s, options):
    with_communion = uses_communion(options)
    if _present(s) and s["reception"] == "yes":
        yield ("reception", "Reception of the Body", prayers.RECEPTION)
    opening = "*All stand. A hymn, psalm, or other suitable anthem is sung or said.*"
    if s["opening"] == "anthems":
        opening = "*All stand for the anthems on pages 249–250 of the Prayer Book.*\n\n**John 11:25–26, Job 19:25–27, Romans 14:7–8, 1 Timothy 6:7 and Job 1:21, Revelation 14:13**"
    yield (
        "procession",
        "Procession of the Body" if _present(s) else "Entrance of the Ministers",
        opening + "\n\n*The Paschal Candle may be carried in procession.*",
    )
    collect = prayers.CHILD if s["age"] == "child" else prayers.ADULT
    yield ("collect", "The Collect", SALUTATION + "\n\n" + collect)
    if s["mourners"] == "yes":
        yield ("mourners", "For those who mourn", prayers.MOURNERS)
    refs = _lessons(s)
    if refs["lesson_1"]:
        yield "first_lesson"
    if refs["psalm"]:
        yield "psalm"
    if refs["lesson_2"]:
        yield "second_lesson"
    if refs["second_psalm"]:
        if refs["psalm"]:
            yield (
                "second_psalm",
                "Psalm after the Epistle",
                "**" + refs["second_psalm"] + "**",
            )
        else:
            yield "psalm"
    if refs["gospel"]:
        yield (
            "gospel"
            if with_communion
            else ("reading", "The Gospel", "**{{ gospel_reference }}**")
        )
    yield "sermon"
    yield (
        "creed",
        "The Apostles’ Creed",
        "*The Officiant invites the people to stand and says*\n\nLet us confess the Faith in the words of the Apostles’ Creed:\n\n*Officiant and People*\n\n"
        + CREED,
    )
    if not with_communion:
        yield ("lords_prayer", "The Lord’s Prayer", _lords_prayer(s))
    response = "\n\n*Reader* Lord, in your mercy:  \n*People* **Hear our prayer.**"
    yield (
        "intercessions",
        "The Prayers of the People",
        "\n\n".join(
            (
                "*The Deacon or other person appointed says*\n\nLet us pray, saying, “Hear our prayer.”",
                *(petition + response for petition in prayers.PETITIONS),
                prayers.CONCLUSION,
            )
        ),
    )
    if with_communion:
        from .pastoral import communion

        yield "peace"
        yield from communion("burial", options)
        yield ("post_communion", "Post Communion Prayer", prayers.POST_COMMUNION)
    if _present(s):
        yield ("commendation", "The Commendation", prayers.COMMENDATION)
    if s["leader"] in ("bishop", "priest"):
        yield "blessing"
    yield (
        "dismissal",
        "The Dismissal",
        "*Deacon or other Minister* " + prayers.DISMISSAL,
    )
    if _present(s) and s["departure"] != "none":
        choice = s["departure"]
        if choice == "anthems":
            text = prayers.DEPARTURE
        elif choice == "hymn":
            text = "*A hymn may be sung as the body is borne from the church.*"
        else:
            text = canticle(choice)
        yield ("departure", "Departure from the church", text)


def _committal(s):
    priest = s["leader"] in ("priest", "bishop")
    if s["plan"] == "delayed" and s["delayed_lesson"] != "none":
        yield (
            "delayed_lesson",
            "Lesson at the Committal",
            "**" + s["delayed_lesson"] + "**",
        )
        yield ("homily", "The Homily", "*A brief homily follows the lesson.*")
    if s["anthem"] != "none":
        text = (
            prayers.ANTHEM
            if s["anthem"] == "man"
            else "*The alternate anthems on page 260 of the Prayer Book are said.*\n\n**John 6:37, Romans 8:11, Psalm 16:10 and 16:12**"
        )
        yield ("anthem", "Anthems at the Committal", text)
    if priest and s["place"] == "ground" and s["grave"] == "yes":
        yield ("grave", "Blessing of the grave", prayers.GRAVE)
    locations = {
        "ground": "the ground",
        "deep": "the deep",
        "resting": "its resting place",
        "fire": "be consumed by fire",
    }
    words = prayers.COMMITTAL
    if s["place"] != "fire" and s["form"] == "alternative":
        relative = "this beloved child" if s["age"] == "child" else "our dear {brother}"
        words = prayers.ALTERNATIVE.replace("{relative}", relative)
    if s["place"] == "ground":
        words = "*While earth is cast upon the coffin, the Officiant says*\n\n" + words
    yield (
        "committal",
        "The Committal",
        words.replace("{place}", locations[s["place"]]),
    )
    yield (
        "committal_prayer",
        "The Lord’s Prayer",
        SALUTATION + "\n\n" + _lords_prayer(s),
    )
    if s["prayer"] != "none":
        yield ("additional", "Additional prayer", prayers.PRAYERS[s["prayer"]])
    if s["rest"] == "yes":
        yield ("rest", "Rest eternal", prayers.REST)
    if priest and s["blessing"] == "yes":
        yield ("committal_blessing", "The Blessing", prayers.BLESSING)
    yield ("committal_dismissal", "The Dismissal", "*Officiant* " + prayers.DISMISSAL)


def sequence(options):
    validate(options)
    s = _settings(options)
    plan = s["plan"]
    if plan == "reception":
        parts = [("reception", "Reception of the Body", prayers.RECEPTION)]
    else:
        parts = []
        if plan in _OFFICE:
            parts.extend(_office(s, options))
        if plan in _COMMITTAL:
            committal = list(_committal(s))
            parts = committal + parts if plan == "before" else parts + committal
    return [
        part if isinstance(part, str) else (part[0], part[1], _wording(part[2], s))
        for part in parts
    ]
