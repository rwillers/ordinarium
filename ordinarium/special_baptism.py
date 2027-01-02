"""Holy Baptism outside the Easter Vigil, BCP 2019, fifth printing, pp. 161–173.

Liturgical texts © Anglican Church in North America. Exceptional administrations
(p. 173) are for reference and do not change the public order of Baptism.
"""

from . import vigil_initiation as initiation
from .office_prayers import CONTEMPORARY, TRADITIONAL
from .pastoral import communion

COMMUNION = ("Holy Communion", {"yes": "Include", "no": "Omit"})
LORDS_PRAYER = (
    "The Lord’s Prayer",
    {"traditional": "Our Father, who art…", "contemporary": "Our Father in heaven…"},
)
OPENING = (
    "Prayers before the Collect",
    {
        "brief": "None",
        "full": "Eucharistic opening prayers",
        "confession": "Prayers with Confession",
    },
)
FONT = {
    "candidates": initiation.OPTIONS["special.candidates"],
    "font": (
        "Movement to the font",
        {
            "here": "Start at the font",
            "move": "Walk after the prayers",
            "procession": "Procession with music",
        },
    ),
    "signing": initiation.OPTIONS["special.signing"],
    "gifts": (
        "Gifts after Baptism",
        {
            "none": "None",
            "garment": "White garment",
            "candle": "Candle",
            "both": "White garment and candle",
        },
    ),
}
OPTIONS = {
    "special.baptism_leader": (
        "Who presides?",
        {
            "priest": "Priest",
            "bishop": "Bishop",
            "deacon": "Deacon delegated by the bishop",
        },
    ),
    "special.baptism_communion": COMMUNION,
    "special.baptism_prayer": LORDS_PRAYER,
    "special.baptism_greeting": (
        "Opening greeting",
        {"usual": "Blessed be God…", "seasonal": "Seasonal greeting"},
    ),
    "special.baptism_opening": OPENING,
    **{"special.baptism_" + key: field for key, field in FONT.items()},
    "special.baptism_water": (
        "Thanksgiving over the Water",
        {"regenerate": "Made regenerate", "born": "Born again"},
    ),
}
GROUPS = [
    ("Order of service", list(OPTIONS)[:5]),
    ("At the font", list(OPTIONS)[5:]),
]

_VERSES = """*{leader}* There is one Body and one Spirit;  \n*People* **There is one hope in God’s call to us;**  \n*{leader}* One Lord, one Faith, one Baptism;  \n*People* **One God and Father of all.**"""
_GREETING = """*The People standing, the {leader} says*

Blessed be God: the Father, the Son, and the Holy Spirit.  \n*People* **And blessed be his kingdom, now and for ever. Amen.**"""

_GARMENT = """*The {leader} says*

Receive this white garment as a token of the righteousness given you by God’s grace in this Sacrament of Baptism, and as a sign that you should always give yourself to holy living for the glory of Jesus Christ our Lord. **Amen.**"""

_CANDLE = """*The {minister} lights a candle from the Paschal Candle and gives it to the newly baptized, saying,*

N., receive the light of our Lord Jesus Christ who said: ‘I am the light of the world. Whoever follows me will not walk in darkness, but will have the light of life.’"""


def uses_communion(options):
    return (
        options.get("special.baptism_leader") != "deacon"
        and options.get("special.baptism_communion", "yes") == "yes"
    )


def visible(options):
    keys = set(OPTIONS)
    if uses_communion(options):
        keys.discard("special.baptism_prayer")
    if options.get("special.baptism_leader") == "deacon":
        keys.difference_update(
            {
                "special.baptism_communion",
                "special.baptism_water",
                "special.baptism_opening",
            }
        )
    return keys


def check_choices(definitions, options):
    for key, (label, choices) in definitions.items():
        if key in options and (
            not isinstance(options[key], str) or options[key] not in choices
        ):
            raise ValueError(f"Check your selection for {label}.")


def validate(options):
    check_choices(OPTIONS, options)


def opening_prayers(form):
    if form == "brief":
        return []
    parts = ["purity", "law"]
    if form == "confession":
        parts.append("confession")
    # The editor positions both alternatives using one visible Kyrie row.
    # The ordinary renderer retains only the chosen acclamation.
    return [*parts, "kyrie", "trisagion", "gloria"]


LESSONS = ("collect", "first_lesson", "psalm", "second_lesson", "gospel", "sermon")


def opening(options, leader, prefix):
    parts = [
        (
            "acclamation"
            if options.get(prefix + "greeting") == "seasonal"
            else ("greeting", "The Acclamation", _GREETING.format(leader=leader))
        ),
        ("versicles", "The Baptismal Versicles", _VERSES.format(leader=leader)),
    ]
    if leader != "Deacon":
        parts.extend(opening_prayers(options.get(prefix + "opening", "brief")))
    return [*parts, *LESSONS]


def at_font(parts, options, leader, prefix):
    """Adapt the shared rite at its rubric boundaries, preserving placement IDs."""
    location = options.get(prefix + "font", "here")
    gifts = options.get(prefix + "gifts", "none")
    rows = []
    for key, title, text in parts:
        if not rows and location == "here":
            text = "*At the font.*\n\n" + text
        if key == ("baptism" if leader == "Deacon" else "water") and location != "here":
            direction = "*The ministers, candidates, and sponsors go to the font.*"
            if location == "procession":
                direction += "\n\n*A suitable psalm, such as Psalm 42, or a hymn or anthem may be sung.*"
            rows.append(
                (
                    "font",
                    (
                        "Procession to the Font"
                        if location == "procession"
                        else "At the Font"
                    ),
                    direction,
                )
            )
        if key == "water":
            # Movement is a separate placement so that music can be attached to it.
            text = text.split("\n\n", 1)[1]
            if options.get(prefix + "water") == "born":
                text = text.replace("made regenerate", "born again")
        if key == "signing":
            text = text.removesuffix(
                "\n\n*If garments or candles are presented, they are given here.*"
            )
        rows.append((key, title, text))
        if key == "signing":
            if gifts in ("garment", "both"):
                rows.append(
                    ("garment", "The White Garment", _GARMENT.format(leader=leader))
                )
            if gifts in ("candle", "both"):
                minister = "Deacon" if leader == "Deacon" else f"Deacon or {leader}"
                rows.append(
                    (
                        "candle",
                        "The Baptismal Candle",
                        _CANDLE.format(minister=minister),
                    )
                )
    return rows


def peace(leader):
    return (
        "peace",
        "The Peace",
        f"*{leader}* The Peace of the Lord be always with you.  \n*People* **And with your spirit.**",
    )


def lords_prayer(options, leader, prefix):
    form = (
        CONTEMPORARY
        if options.get(prefix + "prayer") == "contemporary"
        else TRADITIONAL
    )
    return (
        "prayer",
        "The Lord’s Prayer",
        f"*{leader} and People*\n\n**" + form.replace("\n", "  \n") + "**",
    )


def sequence(options):
    validate(options)
    ministry = options.get("special.baptism_leader", "priest")
    leader = {"priest": "Celebrant", "bishop": "Bishop", "deacon": "Deacon"}[ministry]
    parts = opening(options, leader, "special.baptism_")
    rite = initiation.sequence(
        {
            "special.initiation": "baptism",
            "special.vigil_leader": "authorized" if ministry == "deacon" else ministry,
            "special.candidates": options.get("special.baptism_candidates", "adults"),
            "special.signing": options.get("special.baptism_signing", "long"),
        }
    )
    parts.extend(at_font(rite, options, leader, "special.baptism_"))
    parts.append(peace(leader))
    if uses_communion(options):
        return [
            *parts,
            *communion("baptism", options),
            "post_communion",
            "blessing",
            "dismissal",
        ]
    parts.append(lords_prayer(options, leader, "special.baptism_"))
    if leader == "Deacon":
        parts.append(
            (
                "verse",
                "Concluding Scripture",
                "*The Deacon says an appropriate verse of Scripture, such as 2 Corinthians 13:14.*",
            )
        )
    else:
        parts.append("blessing")
    return parts
