"""Vigil initiation, 2019 BCP fifth printing, pp. 162–172, 183–196, 591–595.
© Anglican Church in North America. Candidate names are represented by initials.
"""

OPTIONS = {
    "special.initiation_position": (
        "When",
        {"lessons": "After the lessons", "sermon": "After the sermon"},
    ),
    "special.initiation": (
        "Order of initiation",
        {
            "renewal": "Renewal of vows",
            "baptism": "Baptism",
            "combined": "Baptism and laying on of hands",
            "confirmation": "Laying on of hands only",
        },
    ),
    "special.candidates": (
        "Baptismal candidates",
        {
            "adults": "Adults and older children",
            "children": "Infants and young children",
            "both": "Both groups",
        },
    ),
    "special.signing": (
        "Signing with the Cross",
        {"long": "Receive the sign…", "short": "You are sealed…"},
    ),
    "special.confirmation": (
        "Confirmation",
        {
            "defend": "Defend, O Lord…",
            "strengthen": "Strengthen, O Lord…",
            "none": "No confirmations",
        },
    ),
    "special.reception": ("Reception", {"no": "Omit", "yes": "Include"}),
    "special.reaffirmation": ("Reaffirmation", {"no": "Omit", "yes": "Include"}),
}


def validate(options):
    for key, (label, values) in OPTIONS.items():
        if key in options and (
            not isinstance(options[key], str) or options[key] not in values
        ):
            raise ValueError(f"Check your selection for {label}.")
    rite = options.get("special.initiation", "renewal")
    leader = options.get("special.vigil_leader", "priest")
    if leader not in ("priest", "bishop", "deacon", "authorized", "lay"):
        raise ValueError("Choose a Vigil officiant.")
    if rite in ("confirmation", "combined"):
        if leader != "bishop":
            raise ValueError(
                "A bishop must preside at Confirmation, Reception or Reaffirmation."
            )
        if options.get("special.confirmation") == "none" and not any(
            options.get(k) == "yes"
            for k in ("special.reception", "special.reaffirmation")
        ):
            raise ValueError(
                "Include Confirmation, Reception or Reaffirmation for the laying on of hands."
            )
    if rite == "baptism" and leader not in ("bishop", "priest", "authorized"):
        raise ValueError(
            "Baptism requires a bishop, priest or deacon specially authorized by the bishop."
        )


# The three orders share the questions of faith and interrogatory Creed.
_RENEWAL = """Through the Paschal mystery, dear friends, we are buried with Christ by Baptism into his death, and raised with him to newness of life. I call upon you, therefore, now that our Lenten observance is ended, to renew the solemn promises and vows of Holy Baptism, by which we once renounced the devil and all his works, and promised to serve God faithfully in his one holy catholic and apostolic Church."""

_RENEWAL_PRAYER = """Almighty God, you have built your Church upon the foundation of the Apostles and Prophets, Jesus Christ himself being the chief cornerstone: Grant us so to be joined together in unity of spirit by their doctrine, that we may be made a holy temple acceptable to you; through Jesus Christ our Lord, who lives and reigns with you and the Holy Spirit, one God, world without end. **Amen.**"""

_EXHORTATION = """Dearly beloved, Scripture teaches that we were all dead in our sins and trespasses, but by grace we may be saved through faith. Our Savior Jesus Christ said, “Unless one is born of water and the Spirit, he cannot enter the kingdom of God”; and he commissioned the Church to “make disciples of all nations, baptizing them in the Name of the Father, and of the Son, and of the Holy Spirit.” Here we ask our heavenly Father that these Candidates, being baptized with water, may be filled with the Holy Spirit, born again, and received into the Church as living members of Christ’s body. Therefore, I urge you to call upon God the Father, through our Lord Jesus Christ, that of his abundant mercy he will grant to these Candidates that which by nature they cannot have."""

_ADULTS = """*The Candidates who are able to answer for themselves are presented individually by their Sponsors, using full names as follows*

I present N.N. to receive the Sacrament of Baptism.

*{leader}* Have you already been baptized?  \n*Candidate* **No.**  \n*{leader}* Do you desire to be baptized?  \n*Candidate* **I do.**"""

_CHILDREN = """*Then the Candidates who are unable to answer for themselves are presented individually by their Godparents and Sponsoring Parents, using full names, as follows*

I present N.N. to receive the Sacrament of Baptism.

*When the following promises are made by Godparents and Sponsoring Parents of infants or young children, the {leader} addresses them*

Today, on behalf of this child, you shall make vows to renounce the devil and all his works, to trust God wholeheartedly, and to serve him faithfully. It is your task to see that this child is taught, as soon as he is able to learn, the meaning of all these vows, and of the Faith that you will profess as revealed in the Holy Scriptures. He must come to put his faith in Jesus Christ, and learn the Creeds, the Lord’s Prayer, the Ten Commandments, and all other things that a Christian ought to know, believe, and do for the welfare of his soul. When he has embraced all these, he is to come to the Bishop to be confirmed, that he may publicly claim the Faith for his own and be further strengthened by the Holy Spirit to serve Christ and his kingdom.

Are you willing and ready to undertake this?  \n*Godparents and Sponsoring Parents* **I am, the Lord being my helper.**"""

_CHAIR = "*The Bishop customarily sits in a chair in front of the Altar Table.*\n\n"
_HANDS_PRESENTATION = """*Bishop* The candidate(s) for Confirmation, Reception and Reaffirmation will now be presented.

*The Candidate(s) and Presenters stand facing the Bishop as their Presenters say*

*Presenters* Reverend Father in God, we present these persons to receive the laying on of hands.  \n*Bishop* Have they been adequately prepared?  \n*Presenters* They have."""

_DELIVERANCE = """*The {leader} then prays over the Baptismal Candidate(s) and may anoint each Candidate with the Oil of Exorcism, saying*

Almighty God deliver you from the powers of darkness and evil, and lead you into the light and obedience of the kingdom of his Son Jesus Christ our Lord. **Amen.**"""

_BAPTISM_PRAYER = """*{leader}* Let us pray.

Almighty and everlasting Father, in your great mercy you saved Noah and his family in the Ark from the destruction of the flood, prefiguring the Sacrament of Holy Baptism. Look mercifully upon these your servants. Wash and sanctify them through your Holy Spirit, that they may be delivered from destruction and received into the Ark of Christ’s Church; and being steadfast in faith, joyful through hope, and rooted in love, they may pass through the turbulent floods of this troublesome world and come into the land of everlasting life, through Jesus Christ our Lord. **Amen.**"""

_WATER = """*If there is a procession to the baptismal font, a psalm, anthem, or hymn may be sung.*

*The Deacon, or the {leader}, pours the water for Baptism.*

*{leader}* The Lord be with you.  \n*People* **And with your spirit.**  \n*{leader}* Lift up your hearts.  \n*People* **We lift them up to the Lord.**  \n*{leader}* Let us give thanks to the Lord our God.  \n*People* **It is right to give him thanks and praise.**

*The {leader} continues*

We thank you, Almighty God, for the gift of water. Over it the Holy Spirit moved in the beginning of creation. Through it you led the children of Israel out of their bondage in Egypt into the land of promise. In it your Son Jesus received the baptism of John in the River Jordan when the Holy Spirit descended upon him as a dove.

We thank you, Father, for the water of Baptism. In it we are buried with Christ in his death. By it we share in his resurrection. Through it we are made regenerate by the Holy Spirit. Therefore in joyful obedience to your Son, we bring into his fellowship those who come to him in faith, baptizing them in the Name of the Father, and of the Son, and of the Holy Spirit.

*Here the {leader} touches the water and says*

Now, Father, sanctify this water by the power of your Holy Spirit. May all who are baptized here be cleansed from sin, be born again, and continue for ever faithful in the risen life of Jesus Christ our Savior. To him, to you, and to the Holy Spirit, be all honor and glory, now and for ever. **Amen.**"""

_BAPTISM = """*The {leader} may say to the Sponsors,*

Name this Candidate/Child.

*Then the {leader} immerses the Candidate or pours water upon the Candidate three times, saying*

N., I baptize you in the Name of the Father, and of the Son, and of the Holy Spirit. **Amen.**"""

_LONG_SIGN = """N., receive the sign of the Cross as a token of your new life in Christ, in which you shall not be ashamed to confess the faith of Christ crucified, to fight bravely under his banner against the world, the flesh, and the devil, and to continue as his faithful soldier and servant to the end of your days. **Amen.**"""

_SHORT_SIGN = """N., you are sealed by the Holy Spirit in Baptism and marked as Christ’s own for ever. **Amen.**"""

_WELCOME = """*When all have been baptized and signed the {leader} says*

Heavenly Father, we thank you that by water and the Holy Spirit you have bestowed upon these your servants the forgiveness of sin, received them as your own children by adoption, made them members of your holy Church, and raised them to the new life of grace. Sustain them, O Lord, in your Holy Spirit, that they may enjoy everlasting salvation through Jesus Christ our Lord. **Amen.**

*{leader}* Let us welcome the newly baptized.

*{leader} and People*

**We receive you into the fellowship of the Church. Confess the faith of Christ crucified, proclaim his resurrection, and share with us in the royal priesthood of all his people.**"""

_HANDS_PRAYER = """*Bishop* Let us now pray for those who have made an adult profession of Faith and who seek the laying on of hands.

Almighty and everliving God, we beseech you to strengthen these your servants for witness and ministry through the power of your Holy Spirit. Daily increase in them your manifold virtues of grace: the spirit of wisdom and understanding, the spirit of counsel and might, the spirit of knowledge and true godliness, and the spirit of holy fear, now and for ever. **Amen.**"""

_DEFEND = """Defend, O Lord, this your servant N. with your heavenly grace, that he may continue yours for ever, and daily increase in your Holy Spirit more and more until he comes into the fullness of your everlasting kingdom."""

_STRENGTHEN = """Strengthen, O Lord, with your Holy Spirit, your servant N.; empower him for your service; and sustain him all the days of his life."""

_RECEPTION = """*Those having made adult professions of faith in other Christian traditions are Received with the laying on of hands as follows.*

Strengthen, O Lord, with your Holy Spirit, your servant N., whom we recognize as a member of the One, Holy, Catholic, and Apostolic Church, and receive into the fellowship of this Communion. Empower him for your service, and sustain him all the days of his life."""

_REAFFIRMATION = """*The Bishop may also accept with the laying on of hands the Reaffirmation of vows by a person who has previously been Confirmed or Received in this Church.*

N., the Holy Spirit, who has begun a good work in you, direct and empower you by his grace, that you may continue in the service of our Lord Jesus Christ all the days of your life."""

_CHRISM = """*The Bishop may make the sign of the Cross with the Oil of Chrism on the forehead of any receiving the laying on of hands, and may say*

N., I sign you with the Cross of our Lord Jesus Christ in the Name of the Father, and of the Son, and of the Holy Spirit."""

_HANDS_CONCLUSION = """*Bishop* Almighty and everliving God, let your fatherly hand ever be upon these your servants; let your Holy Spirit ever be with them; and so lead them in the knowledge and obedience of your Holy Word, that they may faithfully serve you in this life, and joyfully dwell with you in the life to come; through Jesus Christ our Lord. **Amen.**"""


_RENUNCIATIONS = (
    "Do you renounce the devil and all the spiritual forces of wickedness that rebel against God?",
    "Do you renounce the empty promises and deadly deceits of this world that corrupt and destroy the creatures of God?",
    "Do you renounce the sinful desires of the flesh that draw you from the love of God?",
)
_PROMISES = (
    ("Do you turn to Jesus Christ and confess him as your Lord and Savior?", "I do."),
    (
        "Do you joyfully receive the Christian Faith, as revealed in the Holy Scriptures of the Old and New Testaments?",
        "I do.",
    ),
    (
        "Will you obediently keep God’s holy will and commandments, and walk in them all the days of your life?",
        "I will, the Lord being my helper.",
    ),
)
_CREED = (
    (
        "God the Father",
        "I believe in God the Father almighty, creator of heaven and earth.",
    ),
    (
        "Jesus Christ",
        """I believe in Jesus Christ, his only Son, our Lord.
He was conceived by the Holy Spirit
and born of the Virgin Mary.
He suffered under Pontius Pilate,
was crucified, died, and was buried.
He descended to the dead.
On the third day he rose again.
He ascended into heaven,
and is seated at the right hand of the Father.
He will come again to judge the living and the dead.""",
    ),
    (
        "the Holy Spirit",
        """I believe in the Holy Spirit,
the holy catholic Church,
the communion of saints,
the forgiveness of sins,
the resurrection of the body,
and the life everlasting. Amen.""",
    ),
)
_PETITIONS = (
    "That these children may come to confess their faith in Jesus Christ as Lord and Savior.",
    "That all these Candidates may continue in the apostles’ teaching and the fellowship, in the breaking of bread, and in the prayers.",
    "That they may walk in a manner worthy of the calling to which they have been called, ever growing in faith and all heavenly virtues.",
    "That they may persevere in resisting evil, and, whenever they fall into sin, repent and return to the Lord.",
    "That they may proclaim by word and deed the Good News of God in Christ Jesus to a lost and broken world.",
    "That as living members of the Body of Christ, they may grow up in every way into him who is the head.",
    "That, looking to Jesus, they may run with endurance the race set before them, and at the last receive the unfading crown of glory.",
)


def profession(leader, *, renewal=False, baptism=False):
    question, answer = (leader, "People") if renewal else ("Question", "Answer")
    paragraphs = []
    if renewal:
        paragraphs.append(
            f"*{leader}* Do you, here in the presence of God and the Church, renew the solemn promises and vows made at your Baptism and commit yourself to keep them?  \n*People* **I do.**"
        )
    else:
        paragraphs.append(
            f"*The {leader} examines all the Candidates, together with any Godparents and Sponsoring Parents, saying*"
        )
    paragraphs.extend(
        f"*{question}* {text}  \n*{answer}* **I renounce them.**"
        for text in _RENUNCIATIONS
    )
    if baptism:
        paragraphs.append(_DELIVERANCE.format(leader=leader))
    paragraphs.extend(
        f"*{question}* {text}  \n*{answer}* **{reply}**" for text, reply in _PROMISES
    )
    if renewal:
        paragraphs.append(
            f"*{leader}* Let us now reaffirm our faith in the words of the ancient baptismal confession, the Apostles’ Creed."
        )
    else:
        paragraphs.extend(
            [
                "*The Congregation stands.*",
                f"*{leader}* Will you who witness these vows do all in your power to support these persons in their life in Christ?  \n*People* **We will.**",
                f"*{leader}* Let us join with these Candidates to proclaim our faith in the words of the ancient baptismal confession, the Apostles’ Creed.",
            ]
        )
    for person, statement in _CREED:
        response = statement.replace("\n", "  \n")
        paragraphs.append(
            f"*{leader}* Do you believe and trust in {person}?  \n*People* **I do.  \n{response}**"
        )
    return "\n\n".join(paragraphs)


def renewal(leader):
    return [
        (
            "renewal",
            "Renewal of Baptismal Vows",
            f"*The people stand. The {leader} addresses the Congregation.*\n\n"
            + _RENEWAL,
        ),
        (
            "renewal_vows",
            "The Vows and the Apostles’ Creed",
            profession(leader, renewal=True),
        ),
        (
            "renewal_prayer",
            "Prayer after the Renewal of Vows",
            f"*{leader}* Let us pray.\n\n" + _RENEWAL_PRAYER,
        ),
    ]


def presentation(leader, candidates):
    parts = [f"*{leader}* The Candidate(s) for Holy Baptism will now be presented."]
    if candidates != "children":
        parts.append(_ADULTS.format(leader=leader))
    if candidates != "adults":
        parts.append(_CHILDREN.format(leader=leader))
    return "\n\n".join(parts)


def litany(candidates):
    petitions = _PETITIONS[1:] if candidates == "adults" else _PETITIONS
    return "\n\n".join(
        [
            "*The Deacon, or other person appointed, may say*",
            "Let us now pray for these Candidates who are to receive the Sacrament of Baptism.",
            *(
                petition + "  \n**We beseech you to hear us, good Lord.**"
                for petition in petitions
            ),
            "*Other petitions may be added.*",
        ]
    )


def baptism(leader, signing):
    items = []
    # A specially delegated deacon must omit these prayers and Chrism (p. 171).
    chrism = ""
    if leader != "Deacon":
        items.extend(
            [
                (
                    "candidate_prayer",
                    "Prayer for the Baptismal Candidates",
                    _BAPTISM_PRAYER.format(leader=leader),
                ),
                ("water", "Thanksgiving over the Water", _WATER.format(leader=leader)),
            ]
        )
        chrism = " (and may use the Oil of Chrism to do so)"
    if leader == "Celebrant":
        chrism = " (and may use the Oil of Chrism previously consecrated by the Bishop)"
    sign = _SHORT_SIGN if signing == "short" else _LONG_SIGN
    items.extend(
        [
            ("baptism", "Holy Baptism", _BAPTISM.format(leader=leader)),
            (
                "signing",
                "The Sign of the Cross",
                f"*The {leader} makes the sign of the Cross upon the forehead of the newly baptized{chrism}, saying*\n\n{sign}\n\n*If garments or candles are presented, they are given here.*",
            ),
            (
                "welcome",
                "Welcome of the Newly Baptized",
                _WELCOME.format(leader=leader),
            ),
        ]
    )
    return items


def laying_on_of_hands(options):
    items = [("hands_prayer", "Prayer for the Laying on of Hands", _HANDS_PRAYER)]
    form = options.get("special.confirmation", "defend")
    amen = "  \n*People* **Amen.**"
    if form != "none":
        prayer = _DEFEND if form == "defend" else _STRENGTHEN
        items.append(
            (
                "confirmation",
                "Confirmation",
                "*Each confirmand kneels in front of the Bishop. The Bishop, then laying his hands upon the person’s head, prays*\n\n"
                + prayer
                + amen,
            )
        )
    if options.get("special.reception") == "yes":
        items.append(("reception", "Reception", _RECEPTION + amen))
    if options.get("special.reaffirmation") == "yes":
        items.append(("reaffirmation", "Reaffirmation", _REAFFIRMATION + amen))
    items.extend(
        [
            ("hands_chrism", "Optional Signing with Chrism", _CHRISM),
            (
                "hands_conclusion",
                "Prayer after the Laying on of Hands",
                _HANDS_CONCLUSION,
            ),
        ]
    )
    return items


def sequence(options):
    """Return only the embedded rite. The Vigil resumes as directed on p. 594."""
    validate(options)
    rite = options.get("special.initiation", "renewal")
    leader = {
        "priest": "Celebrant",
        "bishop": "Bishop",
        "authorized": "Deacon",
        "deacon": "Deacon",
        "lay": "Lay reader",
    }[options.get("special.vigil_leader", "priest")]
    if rite == "renewal":
        return renewal(leader)
    candidates = options.get("special.candidates", "adults")
    baptizing = rite in ("baptism", "combined")
    items = []
    gather = f"*The Candidates with their Sponsors stand before the {leader}.*\n\n"
    if rite == "combined":
        gather = _CHAIR + gather
    if rite == "baptism":
        items.append(
            (
                "baptism_exhortation",
                "The Exhortation",
                gather + f"*{leader}* " + _EXHORTATION,
            )
        )
        gather = ""
    if baptizing:
        items.append(
            (
                "baptism_presentation",
                "Presentation for Baptism",
                gather + presentation(leader, candidates),
            )
        )
    if rite != "baptism":
        items.append(
            (
                "hands_presentation",
                "Presentation for the Laying on of Hands",
                _HANDS_PRESENTATION if baptizing else _CHAIR + _HANDS_PRESENTATION,
            )
        )
    items.append(
        ("profession", "Profession of Faith", profession(leader, baptism=baptizing))
    )
    if rite == "baptism":
        items.append(
            ("candidate_litany", "Litany for the Candidates", litany(candidates))
        )
    if baptizing:
        items.extend(baptism(leader, options.get("special.signing", "long")))
    if rite != "baptism":
        items.extend(laying_on_of_hands(options))
    return items
