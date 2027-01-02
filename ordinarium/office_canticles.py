"""Invitatories and canticles, 2019 BCP fifth printing, pp. 13–20, 29–31,
43–46, 56 and 79–88. Liturgical text © 2019 Anglican Church in North America.
The accompanying JSON records each sung half-verse in printed order.
"""

import json
from pathlib import Path

from flask import has_app_context

from .liturgical_observances import resolve_observance
from .liturgical_dates import easter_date, resolve_season
from .offices import DAILY, MORNING, EVENING

_LINES = json.loads(Path(__file__).with_suffix(".json").read_text(encoding="utf-8"))

_TITLES = {
    "venite": "Venite · O Come",
    "venite_short": "Venite · O Come",
    "jubilate": "Jubilate · Be Joyful",
    "pascha": "Pascha Nostrum · Christ our Passover",
    "phos": "Phos Hilaron · O Gladsome Light",
    "te_deum": "Te Deum Laudamus · We Praise You, O God",
    "te_deum_short": "Te Deum Laudamus · We Praise You, O God",
    "benedictus_es": "Benedictus es, Domine · A Song of Praise",
    "benedictus": "Benedictus · The Song of Zechariah",
    "magnificat": "Magnificat · The Song of Mary",
    "nunc_dimittis": "Nunc Dimittis · The Song of Simeon",
    "magna": "Magna et Mirabilia · The Song of the Redeemed",
    "surge": "Surge, Illuminare · Arise, shine, for your light has come",
    "kyrie": "Kyrie Pantokrator · A Song of Penitence",
    "quaerite": "Quaerite Dominum · Seek the Lord while he wills to be found",
    "cantemus": "Cantemus Domino · The Song of Moses",
    "dignus": "Dignus Es · A Song to the Lamb",
    "cantate": "Cantate Domino · Sing unto the Lord",
    "ecce": "Ecce, Deus · Surely, it is God who saves me",
    "deus": "Deus Misereatur · God be merciful",
    "benedicite": "Benedicite, Omnia Opera Domini · A Song of Creation",
}
_CITATIONS = {
    "venite": "Psalm 95:1–7, 8–11",
    "venite_short": "Psalm 95:1–7",
    "jubilate": "Psalm 100",
    "pascha": "1 Corinthians 5:7–8; Romans 6:9–11; 1 Corinthians 15:20–22",
    "benedictus_es": "Song of the Three Young Men, 29–34",
    "benedictus": "Luke 1:68–79",
    "magnificat": "Luke 1:46–55",
    "nunc_dimittis": "Luke 2:29–32",
    "magna": "Revelation 15:3–4",
    "surge": "Isaiah 60:1–3, 11, 14, 18–19",
    "kyrie": "Prayer of Manasseh, 1–2, 4, 6–7, 11–15",
    "quaerite": "Isaiah 55:6–11",
    "cantemus": "Exodus 15:1–6, 11–13, 17–18",
    "dignus": "Revelation 4:11; 5:9–10, 13, 14",
    "cantate": "Psalm 98",
    "ecce": "Isaiah 12:2–6",
    "deus": "Psalm 67",
    "benedicite": "Song of the Three Young Men, 35–65",
}
_ANTIPHONS = {
    "earth": "The earth is the Lord’s for he made it",
    "beauty": "Worship the Lord in the beauty of holiness",
    "mercy": "The mercy of the Lord is everlasting",
    "Advent": "Our King and Savior now draws near",
    "Christmastide": "Alleluia. Unto us a child is born",
    "Epiphanytide": "The Lord has shown forth his glory",
    "incarnation": "The Word was made flesh and dwelt among us",
    "Lent": "The Lord is full of compassion and mercy",
    "Easter": "Alleluia. The Lord is risen indeed",
    "Ascension": "Alleluia. Christ the Lord has ascended into heaven",
    "Pentecost": "Alleluia. The Spirit of the Lord renews the face of the earth",
    "Trinity Sunday": "Father, Son, and Holy Spirit, one God",
    "saints": "The Lord is glorious in his saints",
}
_ORDINARY = {"earth", "beauty", "mercy"}
_LENT = {"Lent", "Holy Week", "Maundy Thursday"}
_SONGS = {
    "auto": "Follow the Office and season",
    "te_deum": "Te Deum Laudamus",
    "te_deum_short": "Te Deum Laudamus (short)",
    "benedictus_es": "Benedictus es, Domine · A Song of Praise",
    "benedictus": "Benedictus · The Song of Zechariah",
    "magnificat": "Magnificat · The Song of Mary",
    "nunc_dimittis": "Nunc Dimittis · The Song of Simeon",
    "magna": "The Song of the Redeemed (Advent and Easter)",
    "surge": "Arise, shine (Epiphany)",
    "kyrie": "A Song of Penitence (Lent)",
    "quaerite": "Seek the Lord (Lent)",
    "cantemus": "The Song of Moses (Easter)",
    "dignus": "A Song to the Lamb (Ascension and Easter)",
    "cantate": "Sing unto the Lord (outside penitential seasons)",
    "ecce": "Surely, it is God who saves me",
    "deus": "God be merciful",
    "benedicite": "A Song of Creation (Saturday)",
}


def _select(label, choices, rites=DAILY):
    return {
        "label": label,
        "rites": set(rites),
        "choices": [{"value": v, "label": s} for v, s in choices.items()],
    }


OPTIONS = {
    "office.praise": _select(
        "Opening praise",
        {"praise": "Praise the Lord", "alleluia": "Alleluia outside Lent"},
    ),
    "office.invitatory": _select(
        "Invitatory psalm",
        {
            "venite": "Venite (Pascha Nostrum in Easter Week)",
            "venite_short": "Short Venite outside Lent",
            "jubilate": "Jubilate",
            "pascha": "Pascha Nostrum throughout Eastertide",
        },
        (MORNING,),
    ),
    "office.antiphon": _select(
        "Antiphon before and after the psalm",
        {
            "auto": "Follow the season or feast",
            **{key: _ANTIPHONS[key] for key in ("earth", "beauty", "mercy")},
            "omit": "No antiphon",
        },
        (MORNING,),
    ),
    "office.evening_hymn": _select(
        "Evening hymn",
        {"phos": "Phos Hilaron · O Gladsome Light", "omit": "Omit or use another hymn"},
        (EVENING,),
    ),
    "office.canticle_1": _select("After the first lesson", _SONGS),
    "office.canticle_2": _select("After the second lesson", _SONGS),
}


def canticle(key):
    base = key.removesuffix("_short")
    lines = list(_LINES[base])
    if key in ("te_deum", "venite"):
        lines.extend(_LINES[key + "_final"])
    paragraphs = ["**" + _TITLES[key] + "**"]
    for line in lines:
        if line.endswith(" *") or line.startswith("**"):
            paragraphs.append(line)
        else:
            paragraphs[-1] += "  \n" + line
    if key in _CITATIONS:
        paragraphs.append("###### " + _CITATIONS[key])
    return "\n\n".join(paragraphs)


def _antiphon(day, handle, season, offset, choice):
    if choice == "omit":
        return ""
    key = "Lent" if season in _LENT else "Ascension" if 39 <= offset < 49 else season
    if choice in _ORDINARY:
        key = choice
    else:
        observed = resolve_observance(day, handle) if has_app_context() else None
        feast = observed.handle if observed else handle
        if feast in ("Presentation", "Annunciation"):
            key = "incarnation"
        elif feast == "Transfiguration":
            key = "Epiphanytide"
        elif feast == "AllSaints" or (
            observed
            and observed.style == "Major"
            and observed.priority == 4
            and feast not in ("HolyName", "HolyCrossDay")
        ):
            key = "saints"
    first = _ANTIPHONS.get(key, _ANTIPHONS["earth"])
    return (
        first
        + ": *  \nO come, let us adore him."
        + (" Alleluia." if first.startswith("Alleluia.") else "")
    )


_PRECES = """*All stand.*

*Officiant* O Lord, open our lips;  \n*People* **And our mouth shall proclaim your praise.**

*Officiant* O God, make speed to save us;  \n*People* **O Lord, make haste to help us.**

*Officiant* Glory be to the Father, and to the Son, and to the Holy Spirit;  \n*People* **As it was in the beginning, is now, and ever shall be, world without end. Amen.**"""


def canticle_texts(rite, day, options, handle=None):
    season = resolve_season(day)
    lent = season in _LENT
    morning = rite == MORNING
    gloria = options.get("office.versicles")
    if gloria in ("unison", "alternate"):
        text = (
            "Glory to the Father, and to the Son, and to the Holy Spirit:  \nAs it was in the beginning, is now, and will be for ever. Amen."
            if gloria == "alternate"
            else "Glory be to the Father, and to the Son, and to the Holy Spirit;  \nAs it was in the beginning, is now, and ever shall be, world without end. Amen."
        )
        parts = [_PRECES.rsplit("\n\n", 1)[0], f"*Officiant and People* **{text}**"]
    else:
        parts = [_PRECES]
    if not lent and options.get("office.praise") == "alleluia":
        parts.append("*Officiant and People* **Alleluia.**")
    else:
        parts.append(
            "*Officiant* Praise the Lord.  \n*People* **The Lord’s Name be praised.**"
        )

    if morning:
        offset = (day - easter_date(day.year)).days
        song = options.get("office.invitatory", "venite")
        if 0 <= offset < 7 or song == "pascha" and 0 <= offset < 50:
            parts.append(canticle("pascha"))
        else:
            if (
                song not in {"jubilate", "venite_short"}
                or lent
                and song == "venite_short"
            ):
                song = "venite"
            antiphon = _antiphon(
                day, handle, season, offset, options.get("office.antiphon")
            )
            parts.extend([antiphon, canticle(song), antiphon])
    elif options.get("office.evening_hymn") != "omit":
        parts.append(canticle("phos"))

    first = ("benedictus_es" if lent else "te_deum") if morning else "magnificat"
    second = "benedictus" if morning else "nunc_dimittis"
    result = {"invitatory": "\n\n".join(part for part in parts if part)}
    for role, default in (("canticle_1", first), ("canticle_2", second)):
        selected = options.get("office." + role)
        result[role] = canticle(
            selected if selected in _SONGS and selected != "auto" else default
        )
    return result
