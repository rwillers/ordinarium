"""Confirmation, combined initiation and Renewal, BCP 2019, fifth printing,
pp. 174–196. Liturgical texts © Anglican Church in North America.
"""

from . import special_baptism as baptism
from . import vigil_initiation as initiation
from .pastoral import communion

_PREFIX = "special.confirmation_"
_ORDER = {
    "special.confirmation_order": (
        "Order of service",
        {
            "standalone": "Laying on of hands",
            "combined": "Baptism and laying on of hands",
            "renewal": "Renewal of baptismal vows",
        },
    ),
    "special.confirmation_communion": baptism.COMMUNION,
    "special.confirmation_prayer": baptism.LORDS_PRAYER,
    "special.confirmation_greeting": (
        "Opening greeting",
        {"usual": "Greeting for this service", "seasonal": "Seasonal greeting"},
    ),
    "special.confirmation_opening": baptism.OPENING,
    "special.confirmation_blessing": (
        "Blessing",
        {"fight": "Go forth into the world…", "usual": "The peace of God…"},
    ),
}
_HANDS = {
    "special.confirmation_form": initiation.OPTIONS["special.confirmation"],
    "special.confirmation_reception": initiation.OPTIONS["special.reception"],
    "special.confirmation_reaffirmation": initiation.OPTIONS["special.reaffirmation"],
    "special.confirmation_intercessions": (
        "Additional intercessions",
        {"no": "Omit", "yes": "At the bishop’s invitation"},
    ),
}
_BAPTISM = {_PREFIX + key: field for key, field in baptism.FONT.items()}
OPTIONS = {**_ORDER, **_HANDS, **_BAPTISM}
GROUPS = [
    ("Order of service", list(_ORDER)),
    ("Laying on of hands", list(_HANDS)),
    ("At the font", list(_BAPTISM)),
]

_GREETING = """*The People standing*

*Bishop* The Lord will pour out his Spirit upon all flesh,  \n*People* **And your sons and daughters shall prophesy.**  \n*Bishop* Your old men shall dream dreams,  \n*People* **And your young men shall see visions.**  \n*Bishop* You shall know that the Lord is in the midst of his people,  \n*People* **That he is the Lord and there is none else.**  \n*Bishop* And it shall come to pass  \n*People* **That everyone who calls on the Name of the Lord shall be saved.**

###### Joel 2:27–28, 32T; Acts 2:17, 21T"""

_PRESENTATION = """*The Bishop customarily sits in a chair in front of the Altar Table. The Candidates and Presenters stand facing the Bishop as their Presenters say*

*Presenters* Reverend Father in God, we present these persons to receive the laying on of hands.  \n*Bishop* Have they been adequately prepared?  \n*Presenters* They have."""

_EXHORTATION = """*The Bishop then says*

Dearly beloved, it is essential that those who wish to be Confirmed or Received in this Church publicly confess Jesus Christ as their Lord and Savior; become his disciples; know and affirm the Nicene Creed, the Lord’s Prayer, and the Ten Commandments; and have received instruction in the Holy Scriptures of the Old and New Testaments and the Catechism of the Church. God’s grace is imparted in Baptism, through which we are made God’s children by adoption and given the Holy Spirit. By the power of the Spirit, manifested in gifts and fruit, we are enabled to be God’s people for the sake of the world.

Now, these Candidates desire publicly to confess their faith in Jesus Christ as Savior and their commitment to follow him as Lord. They also desire the strengthening of grace through the laying on of hands, that the Holy Spirit may fill them more and more for their ministry in the Church and in the world."""

_BLESSING = """*Bishop* Go forth into the world in peace, be of good courage, and fight the good fight of faith, that you may finish your course with joy; and the blessing of God Almighty, the Father, the Son, and the Holy Spirit, be among you, and remain with you always. **Amen.**"""


def uses_communion(options):
    # The combined order proceeds to the Offertory (p. 192). Congregational
    # renewal replaces the Creed within the ordinary Eucharist (pp. 194–196).
    return (
        options.get("special.confirmation_order", "standalone") != "standalone"
        or options.get("special.confirmation_communion", "yes") == "yes"
    )


def visible(options):
    order = options.get("special.confirmation_order", "standalone")
    if order == "renewal":
        return {"special.confirmation_order"}
    if order == "combined":
        return set(OPTIONS) - {
            "special.confirmation_communion",
            "special.confirmation_prayer",
        }
    keys = set(_ORDER) | set(_HANDS)
    if uses_communion(options):
        keys.discard("special.confirmation_prayer")
    return keys


def _shared_options(options):
    return {
        "special.vigil_leader": "bishop",
        "special.initiation": (
            "combined"
            if options.get("special.confirmation_order") == "combined"
            else "confirmation"
        ),
        "special.confirmation": options.get("special.confirmation_form", "defend"),
        **{
            "special." + key: options[_PREFIX + key]
            for key in ("reception", "reaffirmation", "candidates", "signing")
            if _PREFIX + key in options
        },
    }


def validate(options):
    baptism.check_choices(OPTIONS, options)
    if options.get("special.confirmation_order") != "renewal":
        initiation.validate(_shared_options(options))


def _examination():
    # Unlike the joint rite, the candidates have already said the Nicene Creed.
    questions = [
        (
            "Do you, here in the presence of God and the Church, renew the solemn promises and vows made at your Baptism and commit to keep them?",
            "I do.",
        ),
        *((question, "I renounce them.") for question in initiation._RENUNCIATIONS),
        *initiation._PROMISES,
    ]
    return "\n\n".join(
        [
            "*The Bishop then addresses the Candidates*",
            *(
                f"*Bishop* {question}  \n*Candidates* **{answer}**"
                for question, answer in questions
            ),
            "*The Bishop addresses the Congregation, saying*",
            "Will you who witness these vows do all in your power to support these persons in their life in Christ?  \n*People* **We will.**",
        ]
    )


def _standalone(options):
    parts = [
        (
            "acclamation"
            if options.get("special.confirmation_greeting") == "seasonal"
            else ("greeting", "The Acclamation", _GREETING)
        ),
        *baptism.opening_prayers(options.get("special.confirmation_opening", "brief")),
        *baptism.LESSONS,
        "creed",
        ("hands_presentation", "The Presentation", _PRESENTATION),
        ("exhortation", "The Exhortation", _EXHORTATION),
        ("examination", "The Examination", _examination()),
    ]
    hands = initiation.laying_on_of_hands(_shared_options(options))
    key, title, text = hands[0]
    # The longer invitation in the combined order applies only after Baptism.
    hands[0] = (
        key,
        title,
        "*The Bishop stands and says*\n\nLet us pray.\n\n" + text.split("\n\n", 1)[1],
    )
    return parts + hands


def _renewal(options):
    first, vows, prayer = initiation.renewal("Celebrant")
    key, title, address = first
    # p. 194 brackets the Easter Vigil reference for other occasions.
    address = address.replace("now that our Lenten observance is ended, ", "")
    return [
        "acclamation",
        *baptism.opening_prayers("full"),
        *baptism.LESSONS,
        (key, title, address),
        vows,
        prayer,
        "intercessions",
        "confession",
        "comfortable_words",
        "peace",
        *communion("confirmation", options),
        "post_communion",
        "blessing",
        "dismissal",
    ]


def sequence(options):
    validate(options)
    order = options.get("special.confirmation_order", "standalone")
    if order == "renewal":
        return _renewal(options)
    if order == "combined":
        parts = baptism.opening(options, "Bishop", _PREFIX)
        rite = initiation.sequence(_shared_options(options))
        parts.extend(baptism.at_font(rite, options, "Bishop", _PREFIX))
    else:
        parts = _standalone(options)
    if options.get("special.confirmation_intercessions") == "yes":
        parts.append(
            ("invitation", "Intercessions", "*The Bishop may invite intercessions.*")
        )
    parts.append(baptism.peace("Bishop"))
    if uses_communion(options):
        parts.extend(
            communion("baptism" if order == "combined" else "confirmation", options)
        )
        parts.append("post_communion")
    else:
        parts.append(baptism.lords_prayer(options, "Bishop", _PREFIX))
    parts.append(
        "blessing"
        if options.get("special.confirmation_blessing") == "usual"
        else ("confirmation_blessing", "The Blessing", _BLESSING)
    )
    if uses_communion(options):
        parts.append("dismissal")
    return parts
