"""The Great Vigil of Easter, 2019 BCP fifth printing pp. 581–595, © Anglican Church in North America."""

from .office_canticles import canticle
from .office_prayers import CONTEMPORARY, TRADITIONAL
from .psalter import psalm_text
from .vigil_initiation import (
    OPTIONS as INIT_OPTIONS,
    sequence as initiation,
    validate as validate_initiation,
)
from .vigil_lessons import (
    OPTIONS as LESSON_OPTIONS,
    sequence as lessons,
    validate as validate_lessons,
)

_LIGHT = {
    "special.vigil_leader": (
        "Officiant",
        {
            "priest": "Priest",
            "bishop": "Bishop",
            "deacon": "Deacon",
            "lay": "Lay reader",
            "authorized": "Deacon authorized by the bishop",
        },
    ),
    "special.mark": ("Mark the Paschal Candle", {"no": "No", "yes": "Yes"}),
    "special.studs": ("Nails or incense studs", {"no": "Omit", "yes": "Include"}),
}

_EASTER = {
    "special.praise": (
        "Hymn of praise",
        {
            "gloria": "Gloria in Excelsis",
            "te_deum": "Te Deum Laudamus",
            "pascha": "Pascha Nostrum",
            "other": "Another hymn",
        },
    ),
    "special.vigil_psalm": (
        "After the Epistle",
        {
            "114": "Psalm 114",
            "other": "Another psalm, hymn or anthem",
            "none": "Go to the Gospel",
        },
    ),
    "special.vigil_blessing": (
        "Blessing",
        {"vigil": "Easter Vigil blessing", "usual": "Usual blessing"},
    ),
    "special.vigil_reserved": (
        "Communion",
        {"no": "No Communion", "yes": "From the reserved Sacrament"},
    ),
}
OPTIONS = {**_LIGHT, **LESSON_OPTIONS, **INIT_OPTIONS, **_EASTER}


def validate(options):
    for key, (label, values) in {**_LIGHT, **_EASTER}.items():
        if key in options and (
            not isinstance(options[key], str) or options[key] not in values
        ):
            raise ValueError(f"Check your selection for {label}.")
    if (
        options.get("special.vigil_reserved") == "yes"
        and options.get("special.vigil_leader") != "authorized"
    ):
        raise ValueError(
            "A deacon needs the bishop’s authorization to administer reserved Communion when a priest is unavailable."
        )
    validate_lessons(options)
    validate_initiation(options)


_FIRE = """*In the darkness, fire is kindled; after which the Celebrant says*

Dear friends in Christ: On this most holy night, in which our Lord Jesus passed over from death to life, the Church invites her members, dispersed throughout the world, to gather in vigil and prayer. For this is the Passover of the Lord, in which, by hearing his Word and celebrating his Sacraments, we share in his victory over death.

*The Celebrant may say the following prayer*

Eternal God, who made this most holy night to shine with the brightness of your one true light: sanctify this new fire, we pray, and so set us aflame with the fire of your love, that with pure hearts and kindled affections we may attain to the radiance of your heavenly glory; through Jesus Christ our Lord. **Amen.**"""

_MARKING = """*As the vertical of the cross is traced the Celebrant says* Christ, yesterday and today,

*As the horizontal is traced the Celebrant says* the beginning and the end,

*As the Alpha is traced* Alpha

*As the Omega is traced* and Omega,

*As the first number of the year is traced the Celebrant says* all time belongs to him,

*As the second number is traced* and all ages;

*As the third number is traced* to him be glory and power,

*As the fourth number is traced* through every age and for ever. **Amen.**"""

_STUDS = """*Nails or incense studs may be inserted into the Paschal Candle.*

By his holy and glorious wounds may Christ our Lord guard and keep us. **Amen.**"""

_LIGHTING = """*The Celebrant lights the Paschal Candle from the newly kindled fire, and says*

May the light of Christ, rising in glory, banish all darkness from our hearts and minds."""

_PROCESSION = """*The Deacon (or the Celebrant if there is no Deacon), bearing the Candle, leads the procession to the chancel, pausing three times and singing or saying*

The light of Christ.  \n*People* **Thanks be to God.**

*If candles have been distributed to members of the Congregation, they are lit from the Paschal Candle. Other candles and lamps in the church, except for those at the Altar, may also be lit.*

*The Paschal Candle is placed in its stand.*"""

_PRELUDE = """Rejoice now, heavenly hosts and choirs of angels,
and let your trumpets shout Salvation
for the victory of our mighty King.
Rejoice and sing now, all the round earth,
bright with a glorious splendor,
for darkness has been vanquished by our eternal King.
Rejoice and be glad now, Mother Church,
and let your holy courts, in radiant light,
resound with the praises of your people.
All you who stand near this marvelous and holy flame,
pray with me to God the Almighty
for the grace to sing the worthy praise of this great light;
through Jesus Christ his Son our Lord,
who lives and reigns with him,
in the unity of the Holy Spirit,
one God, for ever and ever. Amen."""

_EXSULTET = """It is truly right and good, always and everywhere,
with our whole heart and mind and voice to praise you,
the invisible, almighty, and eternal God,
and your only-begotten Son Jesus Christ our Lord;
who paid for us the debt of Adam’s sin,
and by his blood delivered your faithful people;
for he is the true Paschal Lamb, the very Lamb of God,
whose blood marks the doorposts of believers
and makes us holy.
This is the night when you brought our forebears,
the children of Israel, out of bondage in Egypt,
and led them through the Red Sea on dry land.
This is the night when with a pillar of fire
you banished the darkness of our iniquity.
This is the night when all who believe in Christ
are delivered from the gloom of sin,
and are restored to grace and holiness of life.
This is the night when Christ broke the bonds of death and hell,
and rose victorious from the grave.
Our birth would have been no gain,
had we not been redeemed.
How wonderful and beyond our knowing, O God,
is your mercy and loving kindness to us,
that to redeem a slave, you gave a Son.
O wonderful providence of Adam’s sin
destroyed completely by the death of Christ.
O happy fault, which gained for us
so great and glorious a Redeemer.
This is the night of which it is written:
the night shall be as bright as the day.
How holy is this night when wickedness is put to flight,
and sin is washed away.
It restores innocence to the fallen, and joy to those who mourn.
It casts out pride and hatred, and brings peace and concord.
How blessed is this night when earth and heaven are joined,
and Man is reconciled to God.
Therefore, O holy Father, accept our evening sacrifice,
the offering of this candle in your honor,
the work of bees and of your servants’ hands,
the gift of your most holy Church.
May it mingle with the lights of heaven,
and shine continually to drive away all darkness.
May Christ, the Morning Star who knows no setting,
find it ever burning—he who gives his light to all creation,
and who lives and reigns for ever and ever. Amen."""

_GLORIA = """Glory to God in the highest,
and peace to his people on earth.
Lord God, heavenly King,
almighty God and Father,
we worship you, we give you thanks,
we praise you for your glory.
Lord Jesus Christ, only Son of the Father,
Lord God, Lamb of God,
you take away the sin of the world:
have mercy on us.
You are seated at the right hand of the Father:
receive our prayer.
For you alone are the Holy One,
you alone are the Lord,
you alone are the Most High,
Jesus Christ,
with the Holy Spirit,
in the glory of God the Father. Amen."""

_DIALOGUE = """*Deacon* The Lord be with you.  \n*People* **And with your spirit.**  \n*Deacon* Lift up your hearts.  \n*People* **We lift them up to the Lord.**  \n*Deacon* Let us give thanks to the Lord our God.  \n*People* **It is right to give him thanks and praise.**"""

_ACCLAMATION = """*Celebrant* Alleluia! Christ is risen!  \n*People* **The Lord is risen indeed! Alleluia!**

*A joyful fanfare may be played, and bells may be rung. The church is lighted, and the candles at the Altar may now be lighted from the Paschal Candle.*"""

_COLLECT = """*Celebrant* The Lord be with you.  \n*People* **And with your spirit.**  \n*Celebrant* Let us pray.

O God, you made this most holy night to shine with the glory of the Lord’s resurrection: Stir up in your Church that Spirit of adoption which is given to us in Baptism, that we, being renewed both in body and mind, may worship you in sincerity and truth; through Jesus Christ our Lord, who lives and reigns with you, in the unity of the Holy Spirit, one God, now and for ever. **Amen.**"""

_GOSPEL = """*All stand, and the Deacon or Priest reads the Gospel, first saying*

The Holy Gospel of our Lord Jesus Christ according to Matthew.  \n*People* **Glory to you, Lord Christ.**

###### {{ gospel_reference }}

*After the Gospel, the Reader says*

The Gospel of the Lord.  \n*People* **Praise to you, Lord Christ.**"""

_BLESSING = """The God of peace, who brought again from the dead our Lord Jesus Christ, the great Shepherd of the sheep, by the blood of the everlasting covenant, make you perfect in every good work to do his will, working in you that which is well-pleasing in his sight; and the blessing of God Almighty, the Father, the Son, and the Holy Spirit, be among you, and remain with you always. **Amen.**"""


def adapt(part, text, options):
    """Apply pp. 594–595 when there is neither priest nor bishop."""
    leader = options.get("special.vigil_leader", "priest")
    if leader in ("priest", "bishop"):
        return text
    title = "Lay reader" if leader == "lay" else "Deacon"
    if part == "intercessions":
        return (
            text.replace("*The Celebrant may then say the Exhortation.*", "")
            .replace("The Deacon or other person appointed", "The appointed reader")
            .replace("Celebrant", title)
        )
    if part == "dismissal":
        return text.replace("The Deacon, or the Priest,", "The Officiant").replace(
            "*Deacon*", "*Officiant*"
        )
    return text


def _light(options, officiant):
    parts = [("fire", "The new fire", _FIRE.replace("Celebrant", officiant))]
    if options.get("special.mark") == "yes":
        marking = _MARKING.replace("Celebrant", officiant)
        if options.get("special.studs") == "yes":
            marking += "\n\n" + _STUDS
        parts.append(("marking", "Marking the Paschal Candle", marking))
    procession = _PROCESSION
    if officiant != "Celebrant":
        procession = procession.replace(
            "Deacon (or the Celebrant if there is no Deacon)", officiant
        )
    dialogue = (
        _DIALOGUE.replace("*Deacon*", "*Reader*")
        if officiant == "Lay reader"
        else _DIALOGUE
    )
    exsultet = "\n\n".join(
        [
            "*Then the Deacon, or other person appointed, standing near the Candle, customarily sings or says the Exsultet.*",
            _PRELUDE.replace("\n", "  \n"),
            dialogue,
            _EXSULTET.replace("\n", "  \n"),
        ]
    )
    parts.extend(
        [
            (
                "lighting",
                "Lighting the Paschal Candle",
                _LIGHTING.replace("Celebrant", officiant),
            ),
            ("procession", "The Procession", procession),
            ("exsultet", "The Exsultet", exsultet),
        ]
    )
    return parts


def _word(options, officiant):
    praise = options.get("special.praise", "gloria")
    if praise == "gloria":
        song = "**" + _GLORIA.replace("\n", "  \n") + "**"
    elif praise == "other":
        song = "*A hymn of praise is sung or said.*"
    else:
        song = canticle(praise)
    parts = [
        (
            "easter_acclamation",
            "The Easter Acclamation",
            _ACCLAMATION.replace("Celebrant", officiant),
        ),
        ("praise", _EASTER["special.praise"][1][praise], song),
        ("vigil_collect", "The Collect", _COLLECT.replace("Celebrant", officiant)),
        "second_lesson",
    ]
    psalm = options.get("special.vigil_psalm", "114")
    if psalm == "114":
        parts.append(("vigil_psalm", "Psalm 114", psalm_text("114")))
    elif psalm == "other":
        parts.append(
            (
                "vigil_psalm",
                "Psalm, hymn or anthem",
                "*A suitable psalm, hymn, or anthem may be said or sung. The use of “Alleluia” is particularly appropriate.*",
            )
        )
    gospel = (
        _GOSPEL
        if officiant == "Celebrant"
        else _GOSPEL.replace("Deacon or Priest", officiant)
    )
    parts.extend([("vigil_gospel", "The Gospel", gospel), "sermon"])
    return parts


def _ending(options, officiant):
    if officiant != "Celebrant":
        prayer = (
            CONTEMPORARY
            if options.get("lords_prayer.form") == "contemporary"
            else TRADITIONAL
        )
        parts = [
            (
                "vigil_prayer",
                "The Lord’s Prayer",
                "*Officiant and People*\n\n**" + prayer.replace("\n", "  \n") + "**",
            )
        ]
        if options.get("special.vigil_reserved") == "yes":
            parts.append(
                (
                    "reserved",
                    "Communion from the reserved Sacrament",
                    "*The authorized Deacon administers Communion from the Sacrament previously consecrated.*",
                )
            )
        return parts + ["dismissal"]
    return [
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
        (
            "blessing"
            if options.get("special.vigil_blessing") == "usual"
            else ("vigil_blessing", "The Blessing", _BLESSING)
        ),
        "dismissal",
    ]


def sequence(options):
    validate(options)
    leader = options.get("special.vigil_leader", "priest")
    officiant = {"lay": "Lay reader", "deacon": "Deacon", "authorized": "Deacon"}.get(
        leader, "Celebrant"
    )
    parts = _light(options, officiant) + lessons(options)
    early = options.get("special.initiation_position", "lessons") == "lessons"
    if early:
        parts.extend(initiation(options))
    parts.extend(_word(options, officiant))
    if not early:
        parts.extend(initiation(options))
    parts.append("intercessions")
    parts.extend(_ending(options, officiant))
    return parts
