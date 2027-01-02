"""Daily Morning and Evening Prayer, 2019 BCP fifth printing, pp. 11–31, 41–56.

The prayers and rubrics are © 2019 Anglican Church in North America.
Opening and concluding Scripture sentences are identified by reference.
"""

from .liturgical_dates import resolve_season, easter_date
from .offices import DAILY, MORNING, EVENING

# Common forms, pp. 11–13 and 41–43.
INVITATION = "Dearly beloved, the Scriptures teach us to acknowledge our many sins and offenses, not concealing them from our heavenly Father, but confessing them with humble and obedient hearts that we may obtain forgiveness by his infinite goodness and mercy. We ought at all times humbly to acknowledge our sins before Almighty God, but especially when we come together in his presence to give thanks for the great benefits we have received at his hands, to declare his most worthy praise, to hear his holy Word, and to ask, for ourselves and on behalf of others, those things which are necessary for our life and our salvation. Therefore, draw near with me to the throne of heavenly grace."

CONFESSION = "**Almighty and most merciful Father,  \nwe have erred and strayed from your ways like lost sheep.  \nWe have followed too much the devices and desires  \nof our own hearts.  \nWe have offended against your holy laws.  \nWe have left undone those things which we ought to have done,  \nand we have done those things which we ought not  \nto have done;  \nand apart from your grace, there is no health in us.  \nO Lord, have mercy upon us.  \nSpare all those who confess their faults.  \nRestore all those who are penitent, according to your promises  \ndeclared to all people in Christ Jesus our Lord.  \nAnd grant, O most merciful Father, for his sake,  \nthat we may now live a godly, righteous, and sober life,  \nto the glory of your holy Name. Amen.**"

ABSOLUTIONS = (
    "Almighty God, the Father of our Lord Jesus Christ, desires not the death of sinners, but that they may turn from their wickedness and live. He has empowered and commanded his ministers to pronounce to his people, being penitent, the absolution and remission of their sins. He pardons and absolves all who truly repent and genuinely believe his holy Gospel. For this reason, we beseech him to grant us true repentance and his Holy Spirit, that our present deeds may please him, the rest of our lives may be pure and holy, and that at the last we may come to his eternal joy; through Jesus Christ our Lord. **Amen.**",
    "The Almighty and merciful Lord grant you absolution and remission of all your sins, true repentance, amendment of life, and the grace and consolation of his Holy Spirit. **Amen.**",
)

PARDON = "Grant to your faithful people, merciful Lord, pardon and peace; that we may be cleansed from all our sins, and serve you with a quiet mind; through Jesus Christ our Lord. **Amen.**"

CREED = "**I believe in God, the Father almighty,  \ncreator of heaven and earth.  \nI believe in Jesus Christ, his only Son, our Lord.  \nHe was conceived by the Holy Spirit  \nand born of the Virgin Mary.  \nHe suffered under Pontius Pilate,  \nwas crucified, died, and was buried.  \nHe descended to the dead.  \nOn the third day he rose again.  \nHe ascended into heaven,  \nand is seated at the right hand of the Father.  \nHe will come again to judge the living and the dead.  \nI believe in the Holy Spirit,  \nthe holy catholic Church,  \nthe communion of saints,  \nthe forgiveness of sins,  \nthe resurrection of the body,  \nand the life everlasting. Amen.**"

THANKSGIVING = "**Almighty God, Father of all mercies,  \nwe your unworthy servants give you humble thanks  \nfor all your goodness and loving-kindness  \nto us and to all whom you have made.  \nWe bless you for our creation, preservation,  \nand all the blessings of this life;  \nbut above all for your immeasurable love  \nin the redemption of the world by our Lord Jesus Christ;  \nfor the means of grace, and for the hope of glory.  \nAnd, we pray, give us such an awareness of your mercies,  \nthat with truly thankful hearts  \nwe may show forth your praise,  \nnot only with our lips, but in our lives,  \nby giving up our selves to your service,  \nand by walking before you  \nin holiness and righteousness all our days;  \nThrough Jesus Christ our Lord,  \nto whom, with you and the Holy Spirit,  \nbe honor and glory throughout all ages. Amen.**"

CHRYSOSTOM = "Almighty God, you have given us grace at this time, with one accord to make our common supplications to you; and you have promised through your well-beloved Son that when two or three are gathered together in his Name you will grant their requests: Fulfill now, O Lord, our desires and petitions as may be best for us; granting us in this world knowledge of your truth, and in the age to come life everlasting. **Amen.**"

MORNING_COLLECTS = (
    "O God our King, by the resurrection of your Son Jesus Christ on the first day of the week, you conquered sin, put death to flight, and gave us the hope of everlasting life: Redeem all our days by this victory; forgive our sins, banish our fears, make us bold to praise you and to do your will; and steel us to wait for the consummation of your kingdom on the last great Day; through Jesus Christ our Lord. **Amen.**",
    "O God, the King eternal, whose light divides the day from the night and turns the shadow of death into the morning: Drive far from us all wrong desires, incline our hearts to keep your law, and guide our feet into the way of peace; that, having done your will with cheerfulness during the day, we may, when night comes, rejoice to give you thanks; through Jesus Christ our Lord. **Amen.**",
    "O God, the author of peace and lover of concord, to know you is eternal life and to serve you is perfect freedom: Defend us, your humble servants, in all assaults of our enemies; that we, surely trusting in your defense, may not fear the power of any adversaries, through the might of Jesus Christ our Lord. **Amen.**",
    "O Lord, our heavenly Father, almighty and everlasting God, you have brought us safely to the beginning of this day: Defend us by your mighty power, that we may not fall into sin nor run into any danger; and that, guided by your Spirit, we may do what is righteous in your sight; through Jesus Christ our Lord. **Amen.**",
    "Heavenly Father, in you we live and move and have our being: We humbly pray you so to guide and govern us by your Holy Spirit, that in all the cares and occupations of our life we may not forget you, but may remember that we are ever walking in your sight; through Jesus Christ our Lord. **Amen.**",
    "Almighty God, whose most dear Son went not up to joy but first he suffered pain, and entered not into glory before he was crucified: Mercifully grant that we, walking in the way of the Cross, may find it none other than the way of life and peace; through Jesus Christ your Son our Lord. **Amen.**",
    "Almighty God, who after the creation of the world rested from all your works and sanctified a day of rest for all your creatures: Grant that we, putting away all earthly anxieties, may be duly prepared for the service of your sanctuary, and that our rest here upon earth may be a preparation for the eternal rest promised to your people in heaven; through Jesus Christ our Lord. **Amen.**",
)

EVENING_COLLECTS = (
    "Lord God, whose Son our Savior Jesus Christ triumphed over the powers of death and prepared for us our place in the new Jerusalem: Grant that we, who have this day given thanks for his resurrection, may praise you in that City of which he is the light, and where he lives and reigns for ever and ever. **Amen.**",
    "O God, the source of all holy desires, all good counsels, and all just works: Give to your servants that peace which the world cannot give, that our hearts may be set to obey your commandments, and that we, being defended from the fear of our enemies, may pass our time in rest and quietness; through the merits of Jesus Christ our Savior. **Amen.**",
    "Lighten our darkness, we beseech you, O Lord; and by your great mercy defend us from all perils and dangers of this night; for the love of your only Son, our Savior Jesus Christ. **Amen.**",
    "O God, the life of all who live, the light of the faithful, the strength of those who labor, and the repose of the dead: We thank you for the blessings of the day that is past, and humbly ask for your protection through the coming night. Bring us in safety to the morning hours; through him who died and rose again for us, your Son our Savior Jesus Christ. **Amen.**",
    "Lord Jesus, stay with us, for evening is at hand and the day is past; be our companion in the way, kindle our hearts, and awaken hope, that we may know you as you are revealed in Scripture and the breaking of bread. Grant this for the sake of your love. **Amen.**",
    "Lord Jesus Christ, by your death you took away the sting of death: Grant to us your servants so to follow in faith where you have led the way, that we may at length fall asleep peacefully in you and wake up in your likeness; for your tender mercies’ sake. **Amen.**",
    "O God, the source of eternal light: Shed forth your unending day upon us who watch for you, that our lips may praise you, our lives may bless you, and our worship on the morrow give you glory; through Jesus Christ our Lord. **Amen.**",
)

MORNING_MISSION = (
    "Almighty and everlasting God, who alone works great marvels: Send down upon our clergy and the congregations committed to their charge the life-giving Spirit of your grace, shower them with the continual dew of your blessing, and ignite in them a zealous love of your Gospel; through Jesus Christ our Lord. **Amen.**",
    "O God, you have made of one blood all the peoples of the earth, and sent your blessed Son to preach peace to those who are far off and to those who are near: Grant that people everywhere may seek after you and find you; bring the nations into your fold; pour out your Spirit upon all flesh; and hasten the coming of your kingdom; through Jesus Christ our Lord. **Amen.**",
    "Lord Jesus Christ, you stretched out your arms of love on the hard wood of the Cross that everyone might come within the reach of your saving embrace: So clothe us in your Spirit that we, reaching forth our hands in love, may bring those who do not know you to the knowledge and love of you; for the honor of your Name. **Amen.**",
)

EVENING_MISSION = (
    "O God and Father of all, whom the whole heavens adore: Let the whole earth also worship you, all nations obey you, all tongues confess and bless you, and men, women, and children everywhere love you and serve you in peace; through Jesus Christ our Lord. **Amen.**",
    "Keep watch, dear Lord, with those who work, or watch, or weep this night, and give your angels charge over those who sleep. Tend the sick, Lord Christ; give rest to the weary, bless the dying, soothe the suffering, pity the afflicted, shield the joyous; and all for your love’s sake. **Amen.**",
    "O God, you manifest in your servants the signs of your presence: Send forth upon us the Spirit of love, that in companionship with one another your abounding grace may increase among us; through Jesus Christ our Lord. **Amen.**",
)

# Seasonal headings and additional choices, pp. 11, 27–29, 41, 54–56.
OPENINGS = {
    "Any time": ("Philippians 1:2", "John 8:12"),
    "Advent": ("Isaiah 40:3", "Mark 13:35–36"),
    "Christmastide": ("Luke 2:10–11", "Revelation 21:3"),
    "Epiphanytide": ("Malachi 1:11", "Isaiah 60:3"),
    "Lent": ("Matthew 3:2", "1 John 1:8–9"),
    "Holy Week": ("Lamentations 1:12", "Isaiah 53:6"),
    "Easter": ("Colossians 3:1", "1 Corinthians 15:57"),
    "Ascension": ("Hebrews 4:14, 16", "Hebrews 9:24"),
    "Pentecost": ("Acts 1:8", "Revelation 22:17"),
    "Trinity Sunday": ("Revelation 4:8", "Isaiah 6:3"),
    "Days of thanksgiving": ("Proverbs 3:9–10", "Proverbs 3:19–20"),
}
ADDITIONAL = (
    ("Psalm 122:1", "Psalm 26:8"),
    ("Psalm 19:14", "Psalm 141:2"),
    ("Psalm 51:9", "Psalm 51:3"),
    ("Mark 8:34", "Daniel 9:9"),
    ("Habakkuk 2:20", "Psalm 96:9"),
    ("Psalm 43:3", "Psalm 16:8–9"),
    ("Isaiah 57:15", "Psalm 46:4"),
    ("John 4:23", None),
)
CLOSING = ("2 Corinthians 13:14", "Romans 15:13", "Ephesians 3:20–21")


def _choice(label, choices, rites=DAILY):
    return dict(
        label=label,
        rites=set(rites),
        choices=[dict(value=value, label=name) for value, name in choices],
    )


OPTIONS = {
    "office.officiant": _choice(
        "Officiant",
        [("lay", "Layperson"), ("deacon", "Deacon"), ("priest", "Bishop or priest")],
    ),
    "office.opening": _choice(
        "Opening sentence",
        [
            ("seasonal", "Follow the season"),
            *((name, name) for name in OPENINGS),
            *(
                (
                    str(i),
                    (
                        f"{morning} · {evening}"
                        if evening
                        else f"{morning} · Morning only"
                    ),
                )
                for i, (morning, evening) in enumerate(ADDITIONAL)
            ),
            ("omit", "Omit the opening sentence"),
        ],
    ),
    "office.confession": _choice(
        "Confession of sin",
        [
            ("full", "Full invitation"),
            ("short", "Short invitation"),
            ("omit", "Omit if said elsewhere today"),
        ],
    ),
    "office.absolution": _choice(
        "Absolution by a bishop or priest",
        [("full", "Full form"), ("short", "Short form")],
    ),
    "office.creed": _choice(
        "Apostles’ Creed",
        [("include", "Include"), ("omit", "Omit if said elsewhere today")],
    ),
    "office.kyrie": _choice(
        "Kyrie",
        [("traditional", "Lord, have mercy upon us"), ("short", "Lord, have mercy")],
    ),
    "office.lords_prayer": _choice(
        "Lord’s Prayer",
        [
            ("traditional", "Our Father, who art in heaven"),
            ("contemporary", "Our Father in heaven"),
        ],
    ),
    "office.suffrages": _choice(
        "Suffrages",
        [
            ("first", "O Lord, show your mercy upon us"),
            ("second", "We entreat you, O Lord"),
        ],
        (EVENING,),
    ),
    "office.weekday_collect": _choice(
        "Additional collects",
        [
            ("weekly", "Follow the weekday rotation"),
            ("traditional", "Traditional daily pair"),
            ("omit", "Collect of the Day only"),
            *(
                (str(i), name)
                for i, name in enumerate(
                    (
                        "Sunday",
                        "Monday",
                        "Tuesday",
                        "Wednesday",
                        "Thursday",
                        "Friday",
                        "Saturday",
                    )
                )
            ),
        ],
    ),
    "office.mission": _choice(
        "Prayer for mission",
        [
            ("first", "First prayer"),
            ("second", "Second prayer"),
            ("third", "Third prayer"),
            ("litany", "Great Litany follows"),
            ("eucharist", "Eucharist follows"),
        ],
    ),
    "office.thanksgiving": _choice(
        "General Thanksgiving", [("include", "Include"), ("omit", "Omit")]
    ),
    "office.chrysostom": _choice(
        "Prayer of St. John Chrysostom", [("include", "Include"), ("omit", "Omit")]
    ),
    "office.alleluia": _choice(
        "Easter dismissal",
        [("include", "Add Alleluia through Pentecost"), ("omit", "Omit Alleluia")],
    ),
    "office.dismissal": _choice("Concluding sentence", [(ref, ref) for ref in CLOSING]),
}


def _opening(day, evening, choice):
    if choice == "omit":
        return ""
    if choice == "seasonal":
        choice = resolve_season(day)
        if choice == "Maundy Thursday":
            choice = "Holy Week"
    refs = (
        ADDITIONAL[int(choice)]
        if choice.isdigit() and int(choice) < len(ADDITIONAL)
        else OPENINGS.get(choice, OPENINGS["Any time"])
    )
    return refs[evening] or OPENINGS["Any time"][evening]


def _confession(options):
    form = options.get("office.confession")
    if form == "omit":
        return ""
    intro = (
        "Let us humbly confess our sins to Almighty God."
        if form == "short"
        else INVITATION
    )
    if options.get("office.officiant") == "priest":
        cue = "The Priest alone stands and says"
        conclusion = ABSOLUTIONS[options.get("office.absolution") == "short"]
    else:
        cue = "A Deacon or layperson remains kneeling and prays"
        conclusion = PARDON
    return f"*The Officiant says to the People*\n\n{intro}\n\n*Silence is kept. All kneeling, the Officiant and People say*\n\n{CONFESSION}\n\n*{cue}*\n\n{conclusion}"


def _dialogue(lines):
    return "\n\n".join(
        f"*People* **{line}**" if i % 2 else f"*Officiant* {line}"
        for i, line in enumerate(lines)
    )


SALUTATION = _dialogue(
    ("The Lord be with you.", "And with your spirit.", "Let us pray.")
)
SUFFRAGES = _dialogue(
    (
        "O Lord, show your mercy upon us;",
        "And grant us your salvation.",
        "O Lord, guide those who govern us;",
        "And lead us in the way of justice and truth.",
        "Clothe your ministers with righteousness;",
        "And let your people sing with joy.",
        "O Lord, save your people;",
        "And bless your inheritance.",
        "Give peace in our time, O Lord;",
        "And defend us by your mighty power.",
        "Let not the needy, O Lord, be forgotten;",
        "Nor the hope of the poor be taken away.",
        "Create in us clean hearts, O God;",
        "And take not your Holy Spirit from us.",
    )
)
EVENING_SUFFRAGES = "\n\n".join(
    prayer + "  \n**We entreat you, O Lord.**"
    for prayer in (
        "That this evening may be holy, good, and peaceful,",
        "That your holy angels may lead us in paths of peace and goodwill,",
        "That we may be pardoned and forgiven for our sins and offenses,",
        "That there may be peace in your Church and in the whole world,",
        "That we may depart this life in your faith and fear, and not be condemned before the great judgment seat of Christ,",
        "That we may be bound together by your Holy Spirit in the communion of all your saints, entrusting one another and all our life to Christ,",
    )
)
TRADITIONAL = """Our Father, who art in heaven,
hallowed be thy Name,
thy kingdom come,
thy will be done,
on earth as it is in heaven.
Give us this day our daily bread.
And forgive us our trespasses,
as we forgive those
who trespass against us.
And lead us not into temptation,
but deliver us from evil.
For thine is the kingdom,
and the power, and the glory,
for ever and ever. Amen."""
CONTEMPORARY = """Our Father in heaven,
hallowed be your Name,
your kingdom come,
your will be done,
on earth as it is in heaven.
Give us today our daily bread.
And forgive us our sins
as we forgive those
who sin against us.
Save us from the time of trial,
and deliver us from evil.
For the kingdom, the power,
and the glory are yours,
now and for ever. Amen."""


def _weekday_collect(day, evening, choice):
    if choice == "omit":
        return ""
    prayers = EVENING_COLLECTS if evening else MORNING_COLLECTS
    if choice == "traditional":
        return "\n\n".join(prayers[1:3] if evening else prayers[2:4])
    index = (
        int(choice)
        if choice in "0123456" and len(choice) == 1
        else day.isoweekday() % 7
    )
    return prayers[index]


def _dismissal(day, options):
    eastertide = 0 <= (day - easter_date(day.year)).days <= 49
    alleluia = (
        " Alleluia, alleluia."
        if eastertide and options.get("office.alleluia") != "omit"
        else ""
    )
    dialogue = _dialogue(
        ("Let us bless the Lord." + alleluia, "Thanks be to God." + alleluia)
    )
    ref = options.get("office.dismissal")
    return dialogue + "\n\n" + (ref if ref in CLOSING else CLOSING[0])


def prayer_texts(rite, day, options):
    if rite not in DAILY:
        raise ValueError("Choose Morning Prayer or Evening Prayer.")
    evening = rite == EVENING
    mission = options.get("office.mission", "first")
    litany = mission == "litany"
    prayers = EVENING_MISSION if evening else MORNING_MISSION
    prayer = dict(zip(("first", "second", "third"), prayers)).get(mission, "")
    form = (
        CONTEMPORARY
        if options.get("office.lords_prayer") == "contemporary"
        else TRADITIONAL
    )
    mercy = (
        "have mercy."
        if options.get("office.kyrie") == "short"
        else "have mercy upon us."
    )
    kyrie = "  \n".join(f"{name}, {mercy}" for name in ("Lord", "Christ", "Lord"))
    return {
        "opening": _opening(day, evening, options.get("office.opening", "seasonal")),
        "confession": _confession(options),
        "creed": (
            ""
            if options.get("office.creed") == "omit"
            else "*Officiant and People together, all standing*\n\n" + CREED
        ),
        "prayers": SALUTATION + "\n\n*The People kneel or stand.*\n\n**" + kyrie + "**",
        "lords_prayer": "*Officiant and People*\n\n**"
        + form.replace("\n", "  \n")
        + "**",
        "suffrages": (
            EVENING_SUFFRAGES
            if evening and options.get("office.suffrages") == "second"
            else SUFFRAGES
        ),
        "weekday_collect": _weekday_collect(
            day, evening, options.get("office.weekday_collect", "weekly")
        ),
        "mission": prayer,
        "intercessions": (
            "*The Great Litany follows here, or after a hymn or anthem, and concludes the Office.*"
            if litany
            else "*The Officiant may invite the People to offer intercessions and thanksgivings.*\n\n*A hymn or anthem may be sung.*"
        ),
        "thanksgiving": (
            ""
            if litany or options.get("office.thanksgiving") == "omit"
            else "*Officiant and People*\n\n" + THANKSGIVING
        ),
        "chrysostom": (
            "" if litany or options.get("office.chrysostom") == "omit" else CHRYSOSTOM
        ),
        "dismissal": "" if litany else _dismissal(day, options),
    }


# Incipits and collect titles let users recognize their customary prayers
# without having to look up the numbering of the two different Offices.
_COLLECT_NAMES = (
    (
        "Strength to await Christ’s return",
        "Renewal of life",
        "Peace",
        "Grace",
        "Guidance",
        "Endurance",
        "Sabbath rest",
    ),
    (
        "Resurrection hope",
        "Peace",
        "Aid against perils",
        "Protection",
        "The presence of Christ",
        "Faith",
        "The eve of worship",
    ),
)
_MISSION_NAMES = (
    (
        "Almighty and everlasting God",
        "O God, you have made of one blood",
        "Lord Jesus Christ, you stretched out your arms",
    ),
    (
        "O God and Father of all",
        "Keep watch, dear Lord",
        "O God, you manifest in your servants",
    ),
)


def prayer_choices(rite, key):
    """Return a fresh list so labels never leak across Offices or requests."""
    evening = rite == EVENING
    labels = {}
    if key == "office.opening":
        labels = {name: f"{name} · {refs[evening]}" for name, refs in OPENINGS.items()}
        labels.update({str(i): refs[evening] for i, refs in enumerate(ADDITIONAL)})
    elif key == "office.weekday_collect":
        labels["traditional"] = (
            "Peace and Aid against Perils" if evening else "Peace and Grace"
        )
        labels.update({str(i): name for i, name in enumerate(_COLLECT_NAMES[evening])})
    elif key == "office.mission":
        labels = dict(zip(("first", "second", "third"), _MISSION_NAMES[evening]))
    return [
        {"value": item["value"], "label": label}
        for item in OPTIONS[key]["choices"]
        if (label := labels.get(item["value"], item["label"]))
    ]
