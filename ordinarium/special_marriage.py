"""Holy Matrimony and the separate preparatory forms, BCP 2019, pp. 199–214."""

from . import marriage_texts as texts
from .office_prayers import CONTEMPORARY, TRADITIONAL

# The first choice in each group is the planner default, not a required reading.
_READINGS = {
    "lesson_1": {
        "genesis": "Genesis 1:26–28",
        "garden": "Genesis 2:4–9, 15–24",
        "song": "Song of Solomon 2:10–13; 8:6–7",
        "tobit": "Tobit 8:5b–8",
    },
    "psalm": {str(n): f"Psalm {n}" for n in (128, 45, 67, 127)},
    "lesson_2": {
        "corinthians": "1 Corinthians 13:1–13",
        "ephesians": "Ephesians 3:14–19",
        "walk": "Ephesians 5:1–2, 21–33",
        "colossians": "Colossians 3:12–17",
        "john": "1 John 4:7–16",
    },
    "gospel": {
        "cana": "John 2:1–11",
        "beatitudes": "Matthew 5:1–10",
        "light": "Matthew 5:13–16",
        "rock": "Matthew 7:24–29",
        "mark": "Mark 10:6–16",
        "john": "John 15:9–12",
    },
}

_PREFIX = "special.marriage_"
_INCLUDE = {"yes": "Include", "no": "Omit"}
_OMIT = {"no": "Omit", "yes": "Include"}
_FORMS = {"2019": "2019 prayer book", "1662": "Based on the 1662 prayer book"}
OPTIONS = {
    "special.marriage_service": (
        "Plan",
        {
            "wedding": "Holy Matrimony",
            "banns": "Banns of Marriage",
            "declaration": "Declaration of Intention",
            "signing": "Public signing of the Declaration",
        },
    ),
    "special.marriage_asking": (
        "Time of asking",
        {"first": "First", "second": "Second", "third": "Third"},
    ),
    "special.marriage_families": ("Prayers for both families", _INCLUDE),
    "special.marriage_leader": (
        "Officiant",
        {
            "priest": "Priest or bishop",
            "deacon": "Deacon with legal and episcopal permission",
        },
    ),
    "special.marriage_communion": ("Holy Communion", _OMIT),
    "special.marriage_entrance": (
        "Entrance",
        {
            "one": "One procession",
            "two": "Two processions",
            "gather": "Gather without a procession",
        },
    ),
    "special.marriage_examination": ("Questions of consent", _FORMS),
    "special.marriage_presentation": (
        "Presentation",
        {"none": "Omit", "bride": "Present the bride", "both": "Present the couple"},
    ),
    **{
        _PREFIX + key: (label, {**_READINGS[key], "none": "Omit"})
        for key, label in (
            ("lesson_1", "Old Testament or Apocrypha"),
            ("psalm", "Psalm between readings"),
            ("lesson_2", "New Testament"),
            ("gospel", "Gospel"),
        )
    },
    "special.marriage_rings": (
        "Rings",
        {
            "both": "Exchange two rings",
            "bride": "One ring for the bride",
            "groom": "One ring for the groom",
            "none": "No rings",
        },
    ),
    "special.marriage_bless_rings": ("Blessing of the rings", _INCLUDE),
    "special.marriage_ring_words": ("Words at the giving of rings", _FORMS),
    "special.marriage_register": (
        "Sign the parish register",
        {
            "outside": "Immediately after the service",
            "public": "Before the prayers, in public",
        },
    ),
    "special.marriage_repeat": (
        "Lord’s Prayer",
        {"no": "At Communion only", "yes": "Before the prayers and at Communion"},
    ),
    "special.marriage_prayer": (
        "Lord’s Prayer before the intercessions",
        {
            "traditional": "Our Father, who art…",
            "contemporary": "Our Father in heaven…",
        },
    ),
    "special.marriage_peace": ("The Peace", _INCLUDE),
    "special.marriage_introduction": ("Introduce the newlyweds", _OMIT),
    "special.marriage_departure": (
        "Departure",
        {"procession": "Closing procession", "custom": "Local custom"},
    ),
}
GROUPS = [
    (title, [_PREFIX + key for key in fields.split()])
    for title, fields in (
        ("Service", "service asking families leader communion"),
        ("Entrance and consent", "entrance examination presentation"),
        ("Readings", "lesson_1 psalm lesson_2 gospel"),
        ("The marriage", "rings bless_rings ring_words register"),
        ("Prayers and conclusion", "repeat prayer peace introduction departure"),
    )
]


def _choice(options, field):
    key = _PREFIX + field
    return options.get(key, next(iter(OPTIONS[key][1])))


def uses_communion(options):
    return (
        _choice(options, "service") == "wedding"
        and _choice(options, "leader") == "priest"
        and _choice(options, "communion") == "yes"
    )


def _before_prayers(options):
    return not uses_communion(options) or _choice(options, "repeat") == "yes"


def _count_passages(options):
    return sum(
        _choice(options, key) != "none" for key in ("lesson_1", "lesson_2", "gospel")
    )


def visible(options):
    mode = _choice(options, "service")
    if mode != "wedding":
        fields = {"special.marriage_service"}
        if mode == "banns":
            fields.add("special.marriage_asking")
        if mode == "signing":
            fields.add("special.marriage_families")
        return fields
    fields = set(OPTIONS) - {"special.marriage_asking", "special.marriage_families"}
    if _choice(options, "leader") == "deacon":
        fields -= {"special.marriage_communion", "special.marriage_bless_rings"}
    if _choice(options, "rings") == "none":
        fields -= {"special.marriage_bless_rings", "special.marriage_ring_words"}
    if _count_passages(options) < 2:
        fields.discard("special.marriage_psalm")
    if not uses_communion(options):
        fields.discard("special.marriage_repeat")
    if not _before_prayers(options):
        fields.discard("special.marriage_prayer")
    return fields


def validate(options):
    for key, (label, choices) in OPTIONS.items():
        if key in options and (
            not isinstance(options[key], str) or options[key] not in choices
        ):
            raise ValueError(f"Check your selection for {label}.")
    if _choice(options, "service") == "wedding":
        if _choice(options, "communion") == "yes" and not uses_communion(options):
            raise ValueError("A priest or bishop must preside at Holy Communion.")
        if uses_communion(options) and _choice(options, "gospel") == "none":
            raise ValueError("Choose a Gospel reading for Holy Communion.")
        if not _count_passages(options):
            raise ValueError("Choose at least one reading for Holy Matrimony.")


def appointments(options):
    fields = visible(options)
    return {
        key: (
            refs[_choice(options, key)]
            if _PREFIX + key in fields and _choice(options, key) != "none"
            else ""
        )
        for key, refs in _READINGS.items()
    }


def _preparation(options, mode):
    if mode == "banns":
        return [
            (
                "banns",
                "Banns of Marriage",
                texts.BANNS.replace("{asking}", _choice(options, "asking")),
            )
        ]
    if mode == "declaration":
        return [
            (
                "declaration",
                "Declaration of Intention",
                texts.DECLARATION
                + "\n\n*Both parties sign and date the Declaration before the marriage.*",
            )
        ]
    prayer = texts.DECLARATION_PRAYER
    for phrase in ("and for their families", "and their families"):
        prayer = prayer.replace(
            " [" + phrase + "]",
            " " + phrase if _choice(options, "families") == "yes" else "",
        )
    return [
        (
            "address_intention",
            "The Signing of the Declaration of Intention",
            "*After the Peace at a Sunday Eucharist, or at another public gathering, the Officiant says*\n\n"
            + texts.DECLARATION_ADDRESS,
        ),
        (
            "declaration",
            "Declaration of Intention",
            "*The Officiant reads the Declaration.*\n\n" + texts.DECLARATION,
        ),
        (
            "signing",
            "The Signing",
            "*Officiant* Is this your intention?  \n*Couple* It is.\n\n*The betrothed then sign the Declaration.*",
        ),
        ("intention_prayer", "The Prayer", "*The Officiant says*\n\n" + prayer),
    ]


def _opening(options):
    entrance = {
        "one": "The couple enters in a single procession.",
        "two": "The groom and bride enter in separate processions.",
        "gather": "The couple, witnesses and guests gather in the church or another authorized place.",
    }[_choice(options, "entrance")]
    parts = [
        (
            "entrance",
            "The Entrance",
            f"*{entrance} A hymn, psalm, or anthem may be sung, or instrumental music may be played.*",
        ),
        ("address", "The Address", texts.ADDRESS),
    ]
    examination = (
        texts.EXAMINATION_1662
        if _choice(options, "examination") == "1662"
        else texts.EXAMINATION
    )
    questions = [
        f"*The Officiant says to the {role}*\n\n{question}\n\n*{role}* I will."
        for role, question in zip(
            ("Man", "Woman"), examination.split("\n\n"), strict=True
        )
    ]
    parts.append(("consent", "The Consent", "\n\n".join([*questions, texts.SUPPORT])))
    presentation = _choice(options, "presentation")
    if presentation != "none":
        names = (
            "{{ pastoral_bride }}"
            if presentation == "bride"
            else "{{ pastoral_groom }} and {{ pastoral_bride }}"
        )
        parts.append(
            (
                "presentation",
                "The Presentation",
                "*Officiant* Who presents "
                + names
                + " for Holy Matrimony?  \n*Response* We do.",
            )
        )
    parts.append(("marriage_collect", "The Collect of the Day", texts.COLLECT))
    return parts


def _lessons(options):
    readings = appointments(options)
    parts = []
    if readings["lesson_1"]:
        parts.append("first_lesson")
    if readings["lesson_2"]:
        parts.append("second_lesson")
    if readings["gospel"]:
        parts.append(
            "gospel"
            if uses_communion(options)
            else ("reading", "The Gospel", "**{{ gospel_reference }}**")
        )
    if readings["psalm"]:
        parts.insert(1, "psalm")
    return [*parts, "sermon"]


def _marriage(options):
    parts = [("vows", "The Marriage", texts.VOWS)]
    rings = _choice(options, "rings")
    words = texts.PRONOUNCEMENT
    if rings == "none":
        words = words.replace(" [and the giving and receiving of a ring]", "")
    else:
        words = words.replace("[", "").replace("]", "")
        if (
            _choice(options, "leader") == "priest"
            and _choice(options, "bless_rings") == "yes"
        ):
            parts.append(
                (
                    "ring_blessing",
                    (
                        "The Blessing of the Rings"
                        if rings == "both"
                        else "The Blessing of the Ring"
                    ),
                    "*The Bishop or Priest prays over each ring.*\n\n"
                    + texts.RING_BLESSING,
                )
            )
        formula = (
            texts.RING_1662 if _choice(options, "ring_words") == "1662" else texts.RING
        )
        recipients = ("bride", "groom") if rings == "both" else (rings,)
        exchange = [
            "*The giver places the ring on the ring-finger of the other’s left hand and says*"
        ]
        for recipient in recipients:
            giver = "Man" if recipient == "bride" else "Woman"
            exchange.append(
                f"*{giver}* "
                + formula.replace("{recipient}", "{{ pastoral_" + recipient + " }}")
            )
        parts.append(
            (
                "rings",
                (
                    "The Exchange of Rings"
                    if rings == "both"
                    else "The Giving of the Ring"
                ),
                "\n\n".join(exchange),
            )
        )
    parts.append(("pronouncement", "The Pronouncement", words))
    if _choice(options, "register") == "public":
        parts.append(
            (
                "register",
                "Signing of the Register",
                "*The congregational register is signed.*",
            )
        )
    return parts


def _prayers(options):
    parts = []
    if _before_prayers(options):
        form = (
            TRADITIONAL if _choice(options, "prayer") == "traditional" else CONTEMPORARY
        )
        parts.append(
            (
                "marriage_prayer",
                "The Lord’s Prayer",
                "*All standing, the Officiant says*\n\nLet us pray together in the words our Savior taught us.\n\n*People and Officiant*\n\n**"
                + form.replace("\n", "  \n")
                + "**",
            )
        )
    parts.extend(
        [
            ("prayers", "The Prayers", texts.PRAYERS),
            ("marriage_blessing", "The Blessing of the Marriage", texts.BLESSING),
        ]
    )
    if _choice(options, "leader") == "priest":
        parts.append(("nuptial", "The Nuptial Blessing", texts.NUPTIAL))
    if _choice(options, "peace") == "yes":
        parts.append(("marriage_peace", "The Peace", texts.PEACE))
    return parts


def adapt(part, text, options):
    """Keep the stock Eucharistic texts and add the wedding rubrics on p. 210."""
    if part == "offertory":
        return texts.OFFERTORY + "\n\n" + text
    if part == "communion":
        return texts.COMMUNION + "\n\n" + text
    return text


def _ending(options):
    parts = []
    if uses_communion(options):
        from .pastoral import communion

        parts.extend(communion("marriage", options))
        parts.extend(
            [
                ("marriage_post", "Post Communion Prayer", texts.POST_COMMUNION),
                "blessing",
                "dismissal",
            ]
        )
    if _choice(options, "introduction") == "yes":
        parts.append(
            (
                "introduction",
                "Introduction of the Newlyweds",
                "Dearly beloved, please greet {{ pastoral_groom }} and {{ pastoral_bride }}.",
            )
        )
    departure = (
        "The bridal party and their families leave in procession."
        if _choice(options, "departure") == "procession"
        else "The wedding party departs according to local custom."
    )
    if _choice(options, "register") == "outside":
        departure += (
            " The congregational register is signed immediately after the rite."
        )
    parts.append(("departure", "The Departure", f"*{departure}*"))
    return parts


def sequence(options):
    validate(options)
    mode = _choice(options, "service")
    if mode != "wedding":
        return _preparation(options, mode)
    return [
        *_opening(options),
        *_lessons(options),
        *_marriage(options),
        *_prayers(options),
        *_ending(options),
    ]
