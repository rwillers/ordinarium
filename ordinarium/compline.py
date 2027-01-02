"""Compline, 2019 BCP fifth printing pp. 57–65, © Anglican Church in North America.

The short Scripture passages are identified by reference. This Office draws
on its own psalms and readings, independently of either lectionary cycle.
"""

from .liturgical_dates import easter_date
from .office_canticles import canticle
from .office_prayers import CONTEMPORARY, TRADITIONAL, EVENING_MISSION, EVENING_COLLECTS
from .offices import COMPLINE

TITLES = {
    "opening": "Opening prayer",
    "confession": "Confession of sin",
    "invitatory": "Opening versicles",
    "psalm": "The Psalms",
    "lesson_1": "The Reading",
    "prayers": "The Prayers",
    "lords_prayer": "The Lord’s Prayer",
    "collect": "The Collects",
    "watch": "A Prayer for Those Who Watch",
    "intercessions": "Intercessions and thanksgivings",
    "nunc_dimittis": "The Song of Simeon",
    "dismissal": "The Dismissal",
}
_PSALMS = ("4", "31:1-6", "91", "134")
_READINGS = (
    "Jeremiah 14:9",
    "Matthew 11:28-30",
    "Hebrews 13:20-21",
    "1 Peter 5:8-9",
    "Isaiah 26:3-4",
    "Isaiah 30:15",
    "Matthew 6:31-34",
    "2 Corinthians 4:6",
    "1 Thessalonians 5:9-10",
    "1 Thessalonians 5:23",
    "Ephesians 4:26-27",
)


def _choice(label, *choices):
    return dict(
        label=label,
        rites={COMPLINE},
        choices=[dict(value=value, label=name) for value, name in choices],
    )


OPTIONS = {
    "office.night_absolution": _choice(
        "After the confession",
        ("officiant", "Officiant’s prayer"),
        ("absolution", "Bishop or priest absolves"),
    ),
    "office.night_psalms": _choice(
        "Psalms",
        ("all", "Psalms 4, 31:1–6, 91 and 134"),
        *((ref, "Psalm " + ref.replace("-", "–")) for ref in _PSALMS),
    ),
    "office.night_reading": _choice(
        "Short reading", *((ref, ref.replace("-", "–")) for ref in _READINGS)
    ),
    "office.night_kyrie": _choice(
        "Kyrie",
        ("traditional", "Lord, have mercy upon us"),
        ("short", "Lord, have mercy"),
    ),
    "office.night_father": _choice(
        "Lord’s Prayer",
        ("traditional", "Traditional"),
        ("contemporary", "Contemporary"),
        ("traditional_short", "Traditional · short"),
        ("contemporary_short", "Contemporary · short"),
    ),
    "office.night_collect": dict(
        input_type="multi_select",
        **_choice(
            "Collects",
            ("visit", "Visit this place"),
            ("lighten", "Lighten our darkness"),
            ("present", "Be present, O merciful God"),
            ("look", "Look down, O Lord"),
            ("saturday", "Saturday collect on Saturdays"),
        ),
    ),
    "office.night_watch": _choice(
        "Additional prayer",
        ("watch", "Keep watch, dear Lord"),
        ("providence", "O God, your unfailing providence"),
        ("omit", "Omit"),
    ),
}

_OPENING = """*The Officiant begins*

The Lord Almighty grant us a peaceful night and a perfect end. **Amen.**

*Officiant* Our help is in the Name of the Lord;

*People* **The maker of heaven and earth.**"""

_CONFESSION = """*The Officiant continues*

Let us humbly confess our sins to Almighty God.

*Silence may be kept. The Officiant and People then say*

**Almighty God and Father, we confess to you,  \nto one another, and to the whole company of heaven,  \nthat we have sinned, through our own fault,  \nin thought, and word, and deed,  \nand in what we have left undone.  \nFor the sake of your Son our Lord Jesus Christ,  \nhave mercy upon us, forgive us our sins,  \nand by the power of your Holy Spirit  \nraise us up to serve you in newness of life,  \nto the glory of your Name. Amen.**"""

_PARDON = """*The Officiant alone says*

May Almighty God grant us forgiveness of all our sins, and the grace and comfort of the Holy Spirit. **Amen.**"""

_VERSICLES = """*Officiant* O God, make speed to save us;

*People* **O Lord, make haste to help us.**

*Officiant* Glory be to the Father, and to the Son, and to the Holy Spirit;

*People* **As it was in the beginning, is now, and ever shall be, world without end. Amen.**"""

_PRAYERS = """*A period of silence may follow. A suitable hymn may be sung.*

*Officiant* Into your hands, O Lord, I commend my spirit;

*People* **For you have redeemed me, O Lord, O God of truth.**

*Officiant* Keep me, O Lord, as the apple of your eye;

*People* **Hide me under the shadow of your wings.**"""

_COLLECT_OPENING = """*Officiant* O Lord, hear our prayer;

*People* **And let our cry come to you.**

*Officiant* Let us pray."""

_COLLECTS = {
    "visit": "Visit this place, O Lord, and drive far from it all snares of the enemy; let your holy angels dwell with us to preserve us in peace; and let your blessing be upon us always; through Jesus Christ our Lord. **Amen.**",
    "lighten": EVENING_COLLECTS[2],
    "present": "Be present, O merciful God, and protect us through the hours of this night, so that we who are wearied by the changes and chances of this life may rest in your eternal changelessness; through Jesus Christ our Lord. **Amen.**",
    "look": "Look down, O Lord, from your heavenly throne, illumine this night with your celestial brightness, and from the children of light banish the deeds of darkness; through Jesus Christ our Lord. **Amen.**",
}
_SATURDAY = "We give you thanks, O God, for revealing your Son Jesus Christ to us by the light of his resurrection: Grant that as we sing your glory at the close of this day, our joy may abound in the morning as we celebrate the Paschal mystery; through Jesus Christ our Lord. **Amen.**"
_WATCH = {
    "watch": EVENING_MISSION[1],
    "providence": "O God, your unfailing providence sustains the world we live in and the life we live: Watch over those, both night and day, who work while others sleep, and grant that we may never forget that our common life depends upon each other’s toil; through Jesus Christ our Lord. **Amen.**",
    "omit": "",
}
_ANTIPHON = "Guide us waking, O Lord, and guard us sleeping; that awake we may watch with Christ, and asleep we may rest in peace."
_DISMISSAL = """*Officiant* Let us bless the Lord.

*People* **Thanks be to God.**

*The Officiant concludes with the following*

The almighty and merciful Lord, Father, Son, and Holy Spirit, bless us and keep us, this night and evermore. **Amen.**"""


def compline_readings(day, options):
    psalms = options.get("office.night_psalms", "all")
    reading = options.get("office.night_reading", _READINGS[0])
    if psalms == "all":
        psalms = "; ".join(_PSALMS)
    elif psalms not in _PSALMS:
        raise ValueError("Choose a psalm for Compline.")
    if reading not in _READINGS:
        raise ValueError("Choose a short reading for Compline.")
    return {"psalm": psalms, "lesson_1": reading}


def _lords_prayer(form):
    text = CONTEMPORARY if form.startswith("contemporary") else TRADITIONAL
    if form.endswith("_short"):
        text = text.split("\nFor ", 1)[0].rstrip(".") + ". Amen."
    return "*Officiant and People*\n\n**" + text.replace("\n", "  \n") + "**"


def _collects(day, choice):
    saturday = day.weekday() == 5
    if isinstance(choice, list):
        selected = [v for k, v in _COLLECTS.items() if k in choice]
        if saturday and "saturday" in choice:
            selected.append(_SATURDAY)
        if not selected:
            selected = [_COLLECTS["visit"]]
    elif choice == "all":
        selected = list(_COLLECTS.values())
        if saturday:
            selected.append(_SATURDAY)
    elif choice == "auto":
        selected = [_SATURDAY if saturday else _COLLECTS["visit"]]
    else:
        selected = [_COLLECTS[choice]]
    return "\n\n".join([_COLLECT_OPENING, *selected])


def compline_texts(day, options):
    offset = (day - easter_date(day.year)).days
    confession = _CONFESSION
    if options.get("office.night_absolution") == "absolution":
        # The direction on p. 65 gives no separate formula of absolution.
        confession += "\n\n*A Bishop or Priest, if present, may pronounce absolution after the confession.*"
    confession += "\n\n" + _PARDON
    versicles = _VERSICLES
    if not -46 <= offset < 0:
        versicles += "\n\n**Alleluia.**"
    mercy = (
        "have mercy."
        if options.get("office.night_kyrie") == "short"
        else "have mercy upon us."
    )
    kyrie = "  \n".join(f"{name}, {mercy}" for name in ("Lord", "Christ", "Lord"))
    antiphon = _ANTIPHON
    if 0 <= offset <= 49:
        antiphon += " Alleluia, alleluia, alleluia."
    antiphon = "**" + antiphon + "**"
    return {
        "opening": _OPENING,
        "confession": confession,
        "invitatory": versicles,
        "prayers": _PRAYERS + "\n\n**" + kyrie + "**",
        "lords_prayer": _lords_prayer(
            options.get("office.night_father", "traditional")
        ),
        "collect": _collects(day, options.get("office.night_collect", "auto")),
        "watch": _WATCH[options.get("office.night_watch", "watch")],
        "intercessions": "*Silence may be kept, and other intercessions and thanksgivings may be offered.*",
        "nunc_dimittis": "\n\n".join(
            (
                "*The Officiant and People say or sing the Song of Simeon with this Antiphon*",
                antiphon,
                canticle("nunc_dimittis"),
                antiphon,
            )
        ),
        "dismissal": _DISMISSAL,
    }
