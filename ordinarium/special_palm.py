"""Palm Sunday, 2019 BCP fifth printing, pp. 554–558, © Anglican Church in North America."""

import unicodedata

PASSION_OPTIONS = {
    "special.passion": (
        "Passion Gospel",
        {"full": "Full reading", "short": "Short reading"},
    ),
    "special.readers": ("Readers", {"single": "One reader", "parts": "Read in parts"}),
    "special.reader": ("Reader", None),
    "special.narrator": ("Narrator", None),
    "special.jesus": ("Jesus", None),
    "special.pilate": ("Pilate", None),
    "special.others": ("Other voices", None),
    "special.crowd": ("Crowd", {"Congregation": "Congregation", "Choir": "Choir"}),
}

OPTIONS = {
    "special.order": (
        "Order of service",
        {
            "both": "Palms and Eucharist",
            "palms": "Palms only",
            "eucharist": "Eucharist only",
        },
    ),
    "special.palm_leader": (
        "Leader",
        {"priest": "Bishop or priest", "deacon": "Deacon", "lay": "Lay reader"},
    ),
    "special.procession": ("Procession", {"yes": "Include", "no": "Omit"}),
    "special.halt": (
        "Pause for a collect",
        {"no": "No pause", "yes": "Pause and pray"},
    ),
    "special.creed": (
        "Creed and Prayers of the People",
        {"yes": "Include", "no": "Omit both"},
    ),
    "special.psalm": (
        "Psalm at the Eucharist",
        {
            "22:1-22": "Psalm 22:1–22",
            "22:1-11": "Psalm 22:1–11",
            "31:10-18": "Psalm 31:10–18",
        },
    ),
    **PASSION_OPTIONS,
}


def validate_readers(options):
    for key, (label, choices) in PASSION_OPTIONS.items():
        if key not in options:
            continue
        value = options[key]
        if choices is not None:
            if not isinstance(value, str) or value not in choices:
                raise ValueError(f"Check your selection for {label}.")
        elif (
            not isinstance(value, str)
            or len(value) > 80
            or any(
                not (
                    char.isalpha()
                    or unicodedata.category(char) in {"Mn", "Mc"}
                    or char in " .,'’‘-‐‑"
                )
                for char in value
            )
        ):
            raise ValueError(f"Enter a name of up to 80 characters for {label}.")


def validate(options):
    validate_readers(options)
    for key, (label, choices) in OPTIONS.items():
        if key in PASSION_OPTIONS or key not in options:
            continue
        if not isinstance(options[key], str) or options[key] not in choices:
            raise ValueError(f"Check your selection for {label}.")
    if (
        options.get("special.order") != "palms"
        and options.get("special.palm_leader", "priest") != "priest"
    ):
        raise ValueError(
            "Choose Palms only for a deacon or lay reader. A bishop or priest must celebrate Holy Communion."
        )


_ANTHEM = """*The following or some other suitable anthem is said or sung.*

*Celebrant* Hosanna to the Son of David, the King of Israel.  \n*People* **Blessed is he who comes in the Name of the Lord.  \nHosanna in the highest.**"""

_INTRODUCTION = """*The Celebrant then greets the people and gives a brief introduction, inviting them to participate in the celebration using these or other similar words*

Dear brothers and sisters, from the beginning of Lent until now we have been preparing our hearts by repentance and self-sacrifice. Today, with the whole Church, we herald the beginning of the celebration of the Paschal Mystery. On this day our Lord Jesus Christ entered Jerusalem and was welcomed as King with palms and shouts of praise. Today we greet him as our King, though we know his crown was a crown of thorns, and his throne a Cross.

Therefore, I invite you to follow our Lord this Holy Week, from his triumphal entry, through his suffering and death, to the glory of his resurrection.

*Celebrant* The Lord be with you.  \n*People* **And with your spirit.**  \n*Celebrant* Let us pray.

Assist us mercifully with your help, O Lord God of our salvation, that we may enter with joy upon the contemplation of those mighty acts, whereby you have given us life and immortality; through Jesus Christ our Lord, who lives and reigns with you and the Holy Spirit, one God, now and for ever. **Amen.**"""

_ENTRY = """*All standing, the Deacon or Priest reads the Triumphal Entry Gospel, first saying*

The Holy Gospel of our Lord Jesus Christ according to {{ evangelist }}.  \n*People* **Glory to you, Lord Christ.**

###### {{ procession_gospel_reference }}

The Gospel of the Lord.  \n*People* **Praise to you, Lord Christ.**"""

_BLESSING = """*The Celebrant then says*

Let us pray.

We praise you, Almighty God, for the acts of love by which you have redeemed us through your Son Jesus Christ our Lord. On this day he entered the holy city of Jerusalem in triumph, and was hailed as King by those who spread their garments and branches of palm along his way. Sanctify these branches with your blessing, we humbly pray, that they may be for us signs of his victory. Grant that we who bear them in his Name may ever hail him as our King, and follow him in the way that leads to eternal life; who lives and reigns with you, in the unity of the Holy Spirit, one God, now and for ever. **Amen.**

*The opening anthem may be repeated.*"""

_PROCESSION = """*Deacon* Let us go forth in peace.  \n*People* **In the Name of Christ. Amen.**

*During the procession all hold palms or branches, and appropriate hymns or anthems are sung, such as “All glory, laud and honor” and Psalm 118:19-29.*"""

_HALT = """*At a suitable place, the procession may halt while the following, or some other appropriate Collect, is said.*

Almighty God, whose most dear Son went not up to joy but first he suffered pain, and entered not into glory before he was crucified: Mercifully grant that we, walking in the way of the Cross, may find it none other than the way of life and peace; through Jesus Christ our Lord. **Amen.**"""

# The same announcement and posture directions apply to Good Friday (p. 566).
PASSION = (
    "passion",
    "The Passion Gospel",
    """{{ assignments }}

*The Passion Gospel is announced in the following manner*

The Passion of our Lord Jesus Christ according to {{ evangelist }}.

*The customary responses before and after the Gospel are omitted.*

###### {{ gospel_reference }}

*The Passion Gospel may be read or chanted by clergy and lay persons.*

*The Congregation may be seated for the first part of the Passion. All stand at the verse that mentions the arrival at Golgotha ({{ stand_at }}). All may kneel in silence after the verse that mentions Christ’s death ({{ kneel_after }}).*""",
)


def _palms(options):
    leader = {"priest": "Celebrant", "deacon": "Deacon", "lay": "Lay reader"}[
        options.get("special.palm_leader", "priest")
    ]
    procession = options.get("special.procession", "yes") == "yes"
    gather = (
        "*When circumstances permit, the Congregation may gather at a place apart from the church, so that all may go into the church in procession.*\n\n"
        if procession
        else ""
    )
    gather += "*Palms or other branches may be distributed to the people as they arrive, or after the prayer of blessing.*\n\n"
    entry = (
        _ENTRY if leader == "Celebrant" else _ENTRY.replace("Deacon or Priest", leader)
    )
    items = [
        (
            "anthem",
            "The Liturgy of the Palms",
            gather + _ANTHEM.replace("Celebrant", leader),
        ),
        (
            "introduction",
            "Invitation and prayer",
            _INTRODUCTION.replace("Celebrant", leader),
        ),
        ("procession_gospel", "Triumphal Entry Gospel", entry),
        ("branches", "Blessing of the palms", _BLESSING.replace("Celebrant", leader)),
    ]
    if procession:
        text = (
            _PROCESSION.replace("Deacon", leader)
            if leader == "Lay reader"
            else _PROCESSION
        )
        items.append(("procession", "The Procession", text))
        if options.get("special.halt") == "yes":
            items.append(("halt", "Collect during the procession", _HALT))
    return items


def sequence(options):
    validate(options)
    order = options.get("special.order", "both")
    if order == "eucharist":
        items = ["acclamation", "purity", "law", "kyrie", "trisagion"]
    else:
        items = _palms(options)
        if order == "palms":
            return items
    items.extend(
        ["collect", "first_lesson", "psalm", "second_lesson", PASSION, "sermon"]
    )
    if order == "eucharist" or options.get("special.creed", "yes") == "yes":
        items.extend(["creed", "intercessions"])
    items.extend(
        [
            "confession",
            "comfortable_words",
            "peace",
            "offertory",
            "sursum_corda",
            "sanctus",
            "consecration",
            "lords_prayer",
            "fraction",
            "humble_access",
            "agnus_dei",
            "communion",
            "post_communion",
            "blessing",
            "dismissal",
        ]
    )
    return items
