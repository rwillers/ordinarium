"""Ash Wednesday, 2019 BCP fifth printing, pp. 543–552, © Anglican Church in North America."""

from .office_prayers import CONTEMPORARY, TRADITIONAL
from .psalter import psalm_text

OPTIONS = {
    "special.leader": (
        "Officiant",
        {
            "priest": "Bishop or priest",
            "authorized": "Deacon or lay person",
        },
    ),
    "special.communion": (
        "Holy Communion",
        {"yes": "With Communion", "no": "Without Communion"},
    ),
    "special.invitation": (
        "Invitation to a holy Lent",
        {"opening": "At the beginning", "sermon": "After the sermon"},
    ),
    "special.ashes": (
        "Imposition of ashes",
        {"yes": "Include ashes", "no": "Omit ashes"},
    ),
    "special.absolution": (
        "Absolution",
        {"first": "The Father of our Lord…", "second": "Our heavenly Father…"},
    ),
    "special.comfort": ("Comfortable Words", {"yes": "Include", "no": "Omit"}),
    "special.conclusion": ("Prayer for grace", {"yes": "Include", "no": "Omit"}),
}


def validate(options):
    for key, (label, choices) in OPTIONS.items():
        if key in options and (
            not isinstance(options[key], str) or options[key] not in choices
        ):
            raise ValueError(f"Check your selection for {label}.")
    if (
        options.get("special.leader") == "authorized"
        and options.get("special.communion", "yes") == "yes"
    ):
        raise ValueError(
            "A bishop or priest must celebrate Holy Communion. Choose the Lord’s Prayer after the Peace instead."
        )


_OPENING = """*The Ministers may enter in silence, or a hymn, psalm, or anthem may be sung.*

*The People stand, and the Officiant says*

Bless the Lord who forgives all our sins.  \n*People* **His mercy endures for ever.**"""

_INVITATION = """*The Officiant invites the People to the observance of a holy Lent, saying*

Dear People of God: The first Christians observed with great devotion the days of our Lord’s passion and resurrection, and it became the custom of the Church to prepare for them by a season of penitence and fasting. This season of Lent provided a time in which converts to the faith were prepared for Holy Baptism. It was also a time when those who, because of notorious sins, had been separated from the body of the faithful, were reconciled by penitence and forgiveness, and restored to the fellowship of the Church. In this manner, the whole Congregation was put in mind of the message of pardon and absolution set forth in the Gospel of our Savior, and of the need that all Christians continually have to renew our repentance and faith.

I invite you, therefore, in the name of the Church, to the observance of a holy Lent: by self-examination and repentance; by prayer, fasting, and alms-giving; and by reading and meditating on God’s holy Word.

And to make a right beginning, let us now pray for grace, that we may faithfully keep this Lent.

*The Officiant and people kneel. A period of silent prayer follows.*

*The silence after the Invitation to a Holy Lent is an integral part of the rite, and should not be omitted or reduced to a mere pause.*"""

_ASHES = """*The Officiant says*

Almighty God, you have created us from the dust of the earth: Grant that these ashes may be for us a symbol of our mortality and a sign of our penitence, that we may remember that it is by your grace alone that we receive the gift of eternal life in Jesus Christ our Savior. **Amen.**

*Then ashes are imposed with the following words*

Remember that you are dust, and to dust you shall return."""

_CONFESSION = """*The Deacon or other person appointed says*

Let us humbly confess our sins to Almighty God.

*Silence may follow. The Officiant and People together, all kneeling, pray*

**Most holy and merciful Father,
we confess to you, and to one another,
and to the whole communion of saints
in heaven and on earth,
that we have sinned, through our own fault,
in thought, word, and deed;
by what we have done, and by what we have left undone.
We have not loved you with our whole heart, and mind, and strength.
We have not loved our neighbors as ourselves.
We have not forgiven others, as we have been forgiven.
We have been deaf to your call to serve, as Christ served us.
We have not been true to the mind of Christ.
We have grieved your Holy Spirit.**"""

_PETITIONS = (
    "For all our unfaithfulness and disobedience; for the pride, vanity, and hypocrisy of our lives;",
    "For our self-pity and impatience, and our envy of those we think more fortunate than ourselves;",
    "For our unrighteous anger, bitterness, and resentment; for all lies, gossip, and slander against our neighbors;",
    "For our sexual impurity, our exploitation of other people, and our failure to give of ourselves in love;",
    "For our self-indulgent appetites and ways, and our intemperate pursuit of worldly goods and comforts;",
    "For our dishonesty in daily life and work, our ingratitude for your gifts, and our failure to heed your call.",
    "For our blindness to human need and suffering, and our indifference to injustice and cruelty;",
    "For our wastefulness and misuse of your creation, and our lack of concern for those who come after us;",
    "For all false judgments, for prejudice and contempt of others, and for all uncharitable thoughts toward our neighbors;",
    "For our negligence in prayer and worship; for our presumption and abuse of your means of grace;",
    "For seeking the praise of others rather than the approval of God;",
    "For our failure to commend the faith that is in us;",
)

_RESPONSE = "Lord, have mercy upon us:  \n*People* **For we have sinned against you.**"

_LITANY = "\n\n".join(
    [
        _CONFESSION.replace("\n", "  \n").replace("  \n  \n", "\n\n"),
        "*Reader* " + _RESPONSE,
        "*The Reader alone continues, and the People respond*",
        *(petition + "  \n" + _RESPONSE for petition in _PETITIONS),
        "*All then pray*",
        "**Show favor to your people, O Lord, who turn to you in weeping, fasting, and prayer. For you are a merciful God, full of compassion, long-suffering, and abounding in steadfast love. You spare when we deserve punishment, and in your wrath you remember mercy. Spare your people, good Lord, spare us; in the multitude of your mercies, look upon us and forgive us; through the merits and mediation of your blessed Son Jesus Christ our Lord. Amen.**",
    ]
)

_ABSOLUTIONS = {
    "first": "Almighty God, the Father of our Lord Jesus Christ, desires not the death of sinners, but that they may turn from their wickedness and live. He has empowered and commanded his ministers to pronounce to his people, being penitent, the absolution and remission of their sins. He pardons and absolves all who truly repent and genuinely believe his holy Gospel. For this reason, we beseech him to grant us true repentance and his Holy Spirit, that our present deeds may please him, the rest of our lives may be pure and holy, and that at the last we may come to his eternal joy; through Jesus Christ our Lord. **Amen.**",
    "second": "Almighty God, our heavenly Father, who in his great mercy has promised forgiveness of sins to all those who sincerely repent and with true faith turn to him, have mercy upon you, pardon and deliver you from all your sins, confirm and strengthen you in all goodness, and bring you to everlasting life; through Jesus Christ our Lord. **Amen.**",
}

_PARDON = "Grant to your faithful people, merciful Lord, pardon and peace; that we may be cleansed from all our sins, and serve you with a quiet mind; through Jesus Christ our Lord. **Amen.**"

_CONCLUSION = """O Lord our God, grant us grace to desire you with our whole heart:
that desiring you, we may seek you;
and that seeking you, we may find you;
and that finding you, we may love you;
and that loving you, we may hate those sins from which you have delivered us;
through Jesus Christ our Lord. **Amen.**"""


def sequence(options):
    validate(options)
    communion = options.get("special.communion", "yes") == "yes"
    early = options.get("special.invitation", "opening") == "opening"
    invitation = ("invitation", "Invitation to a holy Lent", _INVITATION)
    items = [("opening", "The Acclamation", _OPENING)]
    if early:
        items.append(invitation)
    items.extend(
        [
            (
                "ash_collect",
                "The Collect of the Day",
                "*The Officiant says*\n\n{{ collect_of_the_day | markdown }}",
            ),
            "first_lesson",
            "psalm",
            "second_lesson",
            (
                "gospel"
                if communion
                else ("reading", "The Gospel", "**{{ gospel_reference }}**")
            ),
            "sermon",
        ]
    )
    if not early:
        items.append(invitation)
    items.append(
        (
            "penitence",
            "Call to penitence",
            "*The Officiant says*\n\nLet us now call to mind our sin and the infinite mercy of God.",
        )
    )
    if options.get("special.ashes", "yes") == "yes":
        items.append(("ashes", "Imposition of ashes", _ASHES))
    items.extend(
        [
            (
                "penitential_psalm",
                "Psalm 51:1–17",
                "*All kneel. Psalm 51:1-17 is sung or said.*\n\n"
                + psalm_text("51:1-17"),
            ),
            ("litany", "Confession and Litany of Penitence", _LITANY),
        ]
    )
    if options.get("special.leader") == "authorized":
        items.append(("pardon", "Prayer for pardon and peace", _PARDON))
    else:
        items.append(
            (
                "absolution",
                "The Absolution",
                "*The Bishop, if present, or the Priest, alone stands and says*\n\n"
                + _ABSOLUTIONS[options.get("special.absolution", "first")],
            )
        )
    if options.get("special.comfort", "yes") == "yes":
        items.append("comfortable_words")
    items.append(
        (
            "ash_peace",
            "The Peace",
            "*Officiant* The Peace of the Lord be always with you.  \n*People* **And with your spirit.**",
        )
    )
    if communion:
        items.extend(
            [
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
            ]
        )
    else:
        prayer = (
            CONTEMPORARY
            if options.get("lords_prayer.form") == "contemporary"
            else TRADITIONAL
        )
        items.append(
            (
                "ash_prayer",
                "The Lord’s Prayer",
                "*Officiant and People*\n\n**" + prayer.replace("\n", "  \n") + "**",
            )
        )
    if options.get("special.conclusion", "yes") == "yes":
        speaker = "Celebrant" if communion else "Officiant"
        items.append(
            (
                "conclusion",
                "Prayer for grace",
                f"*{speaker}* Let us pray.\n\n" + _CONCLUSION.replace("\n", "  \n"),
            )
        )
    if communion:
        items.extend(["blessing", "dismissal"])
    return items
