"""Maundy Thursday, 2019 BCP fifth printing, pp. 559–563, © Anglican Church in North America."""

from .psalter import psalm_text

OPTIONS = {
    "special.entrance": (
        "Evening procession",
        {"hymn": "Processional hymn", "silent": "Silent procession"},
    ),
    "special.sentences": ("Opening sentences", {"no": "Omit", "yes": "Include"}),
    "special.washing": (
        "Foot washing after the sermon",
        {"yes": "Include", "no": "Omit"},
    ),
    "special.address": (
        "Invitation to foot washing",
        {
            "all": "Invite everyone",
            "representatives": "Invite representatives",
            "no": "Omit the address",
        },
    ),
    "special.reserve": (
        "Communion on Good Friday",
        {"no": "Do not reserve", "yes": "Reserve the Sacrament"},
    ),
    "special.stripping": (
        "Stripping of the altar",
        {"silent": "In silence", "psalm": "With Psalm 22", "no": "No public ceremony"},
    ),
}


def validate(options):
    for key, (label, choices) in OPTIONS.items():
        if key in options and (
            not isinstance(options[key], str) or options[key] not in choices
        ):
            raise ValueError(f"Check your selection for {label}.")


_ADDRESS = """Fellow servants of our Lord Jesus Christ: On the night before his death, Jesus set an example for his disciples by washing their feet, an act of humble service. He taught that strength and growth in the life of the kingdom of God come not by worldly power and authority, but by such lowly service.

Therefore, I invite you {representatives}who share in the royal priesthood of Christ to come forward, that we may recall whose servants we are by following the example of our Master. Come now remembering his admonition that what will be done for you is also to be done by you to others. Engrave on your hearts and mirror in your actions Jesus’ words: “A servant is not greater than his master, nor is one who is sent greater than the one who sent him. If you know these things, blessed are you if you do them.”"""

_WASHING = "*During the washing of feet, the anthems on page 562 (John 13:12, 14 and John 13:34) or other suitable hymns or anthems may be sung or said.*"

_RESERVE = """*Consecrated elements to be received on Good Friday should be kept in a place apart from the main sanctuary of the church. They may be carried to that place at the end of Communion on Maundy Thursday, prior to the stripping of the Altar. An appropriate hymn or anthem, such as “Now my tongue the mystery telling,” may be sung.*"""


def sequence(options):
    validate(options)
    reserve = options.get("special.reserve") == "yes"
    entrance = (
        "Silent procession"
        if options.get("special.entrance") == "silent"
        else "Processional hymn"
    )
    items = [
        ("entrance", entrance, "*This liturgy is celebrated in the evening.*"),
        (
            "opening",
            "The Acclamation",
            "*Celebrant* Blessed be our God.  \n*People* **Now and for ever. Amen.**",
        ),
    ]
    # The optional opening sentences carry a separate copyright notice on p. 563.
    if options.get("special.sentences") == "yes":
        items.append(
            (
                "sentences",
                "Opening sentences",
                "*The Celebrant says the opening sentences on page 560 of the Book of Common Prayer.*",
            )
        )
    items.extend(
        ["collect", "first_lesson", "psalm", "second_lesson", "gospel", "sermon"]
    )
    if options.get("special.washing", "yes") == "yes":
        address = options.get("special.address", "all")
        if address != "no":
            representatives = (
                "who have been appointed as representatives of the Congregation and "
                if address == "representatives"
                else ""
            )
            items.append(
                (
                    "address",
                    "Invitation to foot washing",
                    _ADDRESS.format(representatives=representatives),
                )
            )
        items.append(("washing", "The Foot-Washing", _WASHING))
    items.extend(
        ["intercessions", "confession", "comfortable_words", "peace", "offertory"]
    )
    if reserve:
        items.append(
            (
                "provision",
                "Provision for Good Friday",
                "*The Sacrament for Holy Communion on Good Friday is consecrated at this service.*",
            )
        )
    items.extend(
        [
            "sursum_corda",
            "sanctus",
            "consecration",
            "lords_prayer",
            "fraction",
            "humble_access",
            "agnus_dei",
            "communion",
        ]
    )
    if reserve:
        items.append(("reservation", "Reservation of the Sacrament", _RESERVE))
    items.append("post_communion")
    stripping = options.get("special.stripping", "silent")
    if stripping != "no":
        rubric = "*The Altar is stripped in silence.*"
        if stripping == "psalm":
            rubric = (
                "*During the stripping of the Altar, Psalm 22 is sung or said without the Gloria Patri.*\n\n"
                + psalm_text("22")
            )
        items.append(("stripping", "Stripping of the Altar", rubric))
    items.append(
        (
            "departure",
            "Departure in silence",
            "*The final blessing and dismissal are omitted. The Congregation departs in silence.*",
        )
    )
    return items
