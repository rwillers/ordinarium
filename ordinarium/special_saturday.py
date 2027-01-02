"""Holy Saturday, 2019 BCP fifth printing, pp. 578–580, © Anglican Church in North America."""

from .office_prayers import CONTEMPORARY, TRADITIONAL

OPTIONS = {
    "special.saturday_collect": (
        "Collect",
        {
            "creator": "O God, Creator…",
            "living": "O God of the living…",
        },
    ),
    "special.saturday_psalm": (
        "Psalm",
        {"130": "Psalm 130", "31:1-6": "Psalm 31:1–6"},
    ),
    "special.homily": ("Homily after the Gospel", {"no": "Omit", "yes": "Include"}),
    "special.saturday_prayer": (
        "The Lord’s Prayer",
        {
            "traditional": "Our Father, who art…",
            "contemporary": "Our Father in heaven…",
        },
    ),
}


def validate(options):
    for key, (label, choices) in OPTIONS.items():
        if key in options and (
            not isinstance(options[key], str) or options[key] not in choices
        ):
            raise ValueError(f"Check your selection for {label}.")


_COLLECTS = {
    "creator": "O God, Creator of heaven and earth: Grant that, as the crucified body of your dear Son was laid in the tomb and rested on this holy Sabbath, so we may await with him the coming of the third day, and rise with him to newness of life; through Jesus Christ our Lord. **Amen.**",
    "living": "O God of the living, on this day your Son our Savior descended to the place of the dead: Look with kindness on all of us who wait in hope for liberation from the corruption of sin and death, and give us a share in the glory of the children of God; through Jesus Christ your Son our Lord. **Amen.**",
}

_ANTHEM = """Man born of woman has but a short time to live,
and is full of misery.
He springs up, and is cut down like a flower;
he flees like a shadow,
and never continues the same.

In the midst of life we are in death:
of whom do we seek strength,
but you, O Lord,
who for our sins are justly displeased?

Yet, O Lord God most holy,
O Lord most mighty,
O holy and most merciful Savior,
deliver us not into the pains of eternal death.

You know, O Lord, the secrets of our hearts;
shut not your ears to our prayer;
but spare us, Lord most holy,
O God most mighty,
O holy and merciful Savior,
most worthy Judge eternal,
do not let us, in this our final hour,
through the pain of death, fall away from you."""

_GRACE = """*The Officiant concludes*

The grace of our Lord Jesus Christ, and the love of God, and the fellowship of the Holy Spirit, be with us all evermore.  \n**Amen.**

###### 2 Corinthians 13:14"""


def sequence(options):
    validate(options)
    collect = _COLLECTS[options.get("special.saturday_collect", "creator")]
    items = [
        (
            "saturday_collect",
            "The Collect for Holy Saturday",
            "*Officiant* Let us pray.\n\n" + collect,
        ),
        "first_lesson",
        "psalm",
        "second_lesson",
        ("reading", "The Gospel", "**{{ gospel_reference }}**"),
    ]
    if options.get("special.homily") == "yes":
        items.append(
            ("homily", "The Homily", "*After the Gospel, a homily may follow.*")
        )
    anthem = "\n\n".join(
        "**" + verse.replace("\n", "  \n") + "**" for verse in _ANTHEM.split("\n\n")
    )
    prayer = (
        CONTEMPORARY
        if options.get("special.saturday_prayer") == "contemporary"
        else TRADITIONAL
    )
    # The two forms on p. 580 omit the concluding doxology.
    prayer = prayer.partition("\nFor ")[0] + "\nAmen."
    items.extend(
        [
            (
                "anthem",
                "The Anthem",
                "*The following is then sung or said.*\n\n" + anthem,
            ),
            (
                "saturday_prayer",
                "The Lord’s Prayer",
                "*Officiant and People*\n\n**" + prayer.replace("\n", "  \n") + "**",
            ),
            ("grace", "The Grace", _GRACE),
        ]
    )
    return items
