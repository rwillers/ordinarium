"""The Service of Lessons, BCP 2019 pp. 586–591, © Anglican Church in North America."""

from .special_friday import _COLLECTS

DEFAULT = "1,5,9"
DATA = [
    (
        "The Creation",
        "Genesis 1:1–2:3",
        ("Psalm 104:1–13", "Psalm 104:1–24", "A Song of Creation · Canticle 10"),
    ),
    ("The Fall", "Genesis 3", ("Psalm 32",)),
    ("The Flood", "Genesis 7:1–5, 11–18; 8:6–20; 9:8–13", ("Psalm 36", "Psalm 46")),
    ("Abraham’s sacrifice of Isaac", "Genesis 22:1–18", ("Psalm 16",)),
    (
        "Israel’s deliverance at the Red Sea",
        "Exodus 14:10–15:1",
        ("The Song of Moses · Canticle 5",),
    ),
    ("God’s presence in a renewed Israel", "Isaiah 4:2–6", ("Psalm 122",)),
    (
        "Salvation offered freely to all",
        "Isaiah 55:1–11",
        ("Surely, it is God who saves me · Canticle 8", "Psalm 42:1–7"),
    ),
    (
        "A new heart and a new spirit",
        "Ezekiel 36:24–28",
        ("Psalm 42:1–7", "Surely, it is God who saves me · Canticle 8"),
    ),
    ("The valley of dry bones", "Ezekiel 37:1–14", ("Psalm 30", "Psalm 126")),
    (
        "The three young men in the furnace",
        "Daniel 3:1–28",
        (
            "A Song of Creation · Canticle 10",
            "A Song of Praise · Benedictus es, Domine",
        ),
    ),
    ("Jonah and the fish", "Jonah 1:1–2:10", ("Psalm 130",)),
    ("The gathering of God’s people", "Zephaniah 3:12–20", ("Psalm 98",)),
]
LESSONS = [dict(number=n, title=t, reference=r) for n, (t, r, _) in enumerate(DATA, 1)]
OPTIONS = {"special.lessons": ("Readings in order", None)}
for n, (_, _, responses) in enumerate(DATA, 1):
    OPTIONS[f"special.response_{n}"] = (
        "Response",
        {
            **{str(i): v for i, v in enumerate(responses, 1)},
            "hymn": "Another hymn, psalm or canticle",
            "none": "No response",
        },
    )
OPTIONS["special.alternate"] = (
    "Collect after Zephaniah",
    {"no": "Appointed collect", "yes": "If the Solemn Collects were omitted on Friday"},
)


def selection(options):
    value = options.get("special.lessons", DEFAULT)
    keys = value.split(",") if isinstance(value, str) else []
    if (
        not 3 <= len(keys) <= 12
        or "5" not in keys
        or len(set(keys)) != len(keys)
        or not set(keys) <= {str(i) for i in range(1, 13)}
    ):
        raise ValueError("Choose at least three different lessons, including Exodus.")
    return [int(k) for k in keys]


def validate(options):
    selection(options)
    for key, (_, values) in OPTIONS.items():
        if values and key in options and options[key] not in values:
            raise ValueError("Choose an available response.")


def sequence(options):
    validate(options)
    rows = [
        (
            "lessons",
            "The Service of Lessons",
            "Let us hear the record of God’s saving deeds in history, remembering how he saved his people in ages past and in the fullness of time sent his Son to be our Redeemer; and let us pray that God may bring to completion in each of us the saving work he has begun.",
        )
    ]
    for number in selection(options):
        title, ref, _ = DATA[number - 1]
        key = f"special.response_{number}"
        response = options.get(key, "1")
        collect = PRAYERS[number - 1]
        if number == 12 and options.get("special.alternate") == "yes":
            collect = _COLLECTS[-1][1]
        paragraphs = [f"###### {ref}"]
        if response != "none":
            paragraphs.append("*Response* · " + OPTIONS[key][1][response])
        paragraphs.extend(["Let us pray.   *Silence*", collect])
        rows.append((f"lesson_{number}", title, "\n\n".join(paragraphs)))
    return rows


PRAYERS = [
    "O God, who wonderfully created, and yet more wonderfully restored, the dignity of human nature: Grant that we may share the divine life of him who humbled himself to share our humanity, your Son Jesus Christ our Lord. **Amen.**",
    "O God, you sent your blessed Son, the seed of the woman, that he might crush the serpent’s head and make all creation new: Grant that, having this hope, we may purify ourselves as he is pure; that, when he comes again with power and great glory, we may be made like him in his eternal and glorious kingdom; through Jesus Christ our Lord. **Amen.**",
    "Grant, Lord, that we who are baptized into the death of your Son our Savior Jesus Christ may continually put to death our evil desires and be buried with him; and that through the grave and gate of death we may pass to our joyful resurrection; through the merits of him who died and was buried and rose again for us, your Son Jesus Christ our Lord. **Amen.**",
    "Almighty God, whose servant Abraham faithfully obeyed your call, and rejoiced to see the day of your Son: Multiply the number of your children by the grace of the Lamb who was slain; that your Church may also rejoice to see your promise to our father Abraham fulfilled; through Jesus Christ our Lord. **Amen.**",
    "O God, whose wonderful deeds of old shine forth even to our own day, by the power of your mighty arm you once delivered your chosen people from slavery under Pharaoh, to be a sign for us of the salvation offered to all nations by the water of Baptism: Grant that all the peoples of the earth may be numbered among the offspring of Abraham, and rejoice in the inheritance of Israel; through Jesus Christ our Lord. **Amen.**",
    "O God, you led your ancient people by a pillar of cloud by day and a pillar of fire by night: Grant that we, who serve you now on earth, may come to the joy of that heavenly Jerusalem, where all tears are wiped away and where your saints for ever sing your praise; through Jesus Christ our Lord. **Amen.**",
    "O God, you have created all things by the power of your Word, and you renew the earth by your Spirit: Give the water of life to all who thirst for you, that they may bring forth abundant fruit in your glorious kingdom; through Jesus Christ our Lord. **Amen.**",
    "Heavenly Father, by the power of your Holy Spirit you promise your faithful people new life in the water of Baptism: Guide and strengthen us by the same Spirit, that we who are born again may serve you in faith and love, and grow into the full stature of your Son Jesus Christ our Lord. **Amen.**",
    "Lord God of our salvation, you speak the word to your scattered people, and raise us up from the valley of death: Breathe your Spirit upon your Church, that we may live and stand before you confident in your risen Son our Savior Jesus Christ. **Amen.**",
    "O God, you know that we are set in the midst of many grave dangers, and because of the frailty of our nature we cannot always stand upright: Grant that your strength and protection may support us in all dangers and carry us through every temptation; through Jesus Christ our Lord. **Amen.**",
    "Almighty God, by the resurrection of your Son you have brought us out of sin into righteousness and out of death into life: Grant to those who are sealed by your Holy Spirit the will and the power to proclaim you to all the world; through Jesus Christ our Lord. **Amen.**",
    "Almighty God, you called your Church to bear witness that you were in Christ reconciling the world to yourself: Give us boldness to proclaim the good news of your love, that all who hear it may be drawn to you; through him who was lifted high upon the Cross, Jesus Christ our Lord. **Amen.**",
]
