RUBRIC_HINTS_BY_OBSERVANCE = {
    "AdventI": (
        "The Exhortation is traditionally read on the First Sunday of Advent.",
    ),
    "LentI": ("The Exhortation is traditionally read on the First Sunday in Lent.",),
    "TrinitySunday": (
        "The Exhortation is traditionally read on Trinity Sunday.",
        "The Athanasian Creed may be used on Trinity Sunday.",
    ),
}


def resolve_service_rubric_hints(observance_handle):
    if not observance_handle:
        return []
    return list(RUBRIC_HINTS_BY_OBSERVANCE.get(observance_handle, ()))


# Pair editorial help with the actual direction from the active rite. Prefixes
# select a rubric, never a spoken response or a user-authored replacement.
_LESSON = (
    "Start with the appointed reading. Choose an alternate if one is listed, or enter a custom reference.",
    "One or more Lessons",
)
_GUIDANCE = {
    "The Summary of the Law": (
        "Choose either the Summary or the Ten Commandments.",
        "Then follows the Summary",
    ),
    "The Kyrie": (
        "Choose the Kyrie or the Trisagion. The Kyrie has its own wording choices.",
        "The Celebrant and People pray",
    ),
    "The Collect of the Day": (
        "Keep the collect appointed for this day or select a replacement for this service.",
        "The Celebrant prays the Collect",
    ),
    "The Lessons (1)": _LESSON,
    "The Lessons (2)": _LESSON,
    "The Lessons (Psalter)": (
        "Choose the psalm and decide whether to end it with the Gloria Patri.",
        "At the end of the psalm",
    ),
    "The Lessons (Gospel)": (
        "Choose the Gospel passage for the deacon or priest to read.",
        "All standing",
    ),
    "The Nicene Creed": (
        "Choose the creed and check the wording your congregation will say together.",
        "On Sundays",
    ),
    "The Prayers of the People": (
        "Choose either rite’s prayers. Check any local names and petitions in the preview.",
        "The Deacon or other person appointed",
    ),
    "The Confession and Absolution of Sin": (
        "Choose the form of confession and the invitation that precedes it.",
        "The Deacon or other person appointed",
    ),
    "The Comfortable Words": (
        "Select the Scripture sentences to include after the absolution.",
        "The Celebrant may then say",
    ),
    "The Offertory": (
        "Choose a Scripture sentence to introduce the offering.",
        "The Celebrant may begin",
    ),
    "The Sursum Corda": (
        "The proper preface follows the opening dialogue. Keep the seasonal choice or choose another for this service.",
        "The Celebrant continues",
    ),
    "The Prayer of Consecration": (
        "Check the wording of the offering and the congregation’s response in the preview.",
        "The People kneel or stand",
    ),
    "The Lord’s Prayer": (
        "Choose the traditional or contemporary wording the congregation will pray.",
        "Celebrant and People together pray",
    ),
    "The Fraction": (
        "Choose the words at the breaking of the bread. Follow the season for Alleluia.",
        "In Lent",
    ),
    "The Prayer of Humble Access": (
        "Choose the opening wording here. To omit the entire prayer, use Plan.",
        "Celebrant and People together may say",
    ),
    "The Ministration of Communion": (
        "Choose an invitation, then check the words used to distribute the bread and cup.",
        "Facing the People",
    ),
    "The Post Communion Prayer": (
        "Either rite’s prayer may follow Communion. This choice leaves the rest of the rite unchanged.",
        "Celebrant and People together say the following",
    ),
    "The Dismissal": (
        "Choose the sending words. The double Alleluia depends on the season.",
        "From the Easter Vigil",
    ),
}


def rubric_guidance(item):
    if item["type"] != "text" or item.get("house_use_applied"):
        return None
    title = item.get("detailed_title") or item["title"]
    guidance = _GUIDANCE.get(title)
    if not guidance:
        return None
    hint, prefix = guidance
    for line in (item.get("text") or "").splitlines():
        line = line.strip()
        if line.startswith("*" + prefix) and line.endswith("*"):
            return {"hint": hint, "rubric": line[1:-1], "section": item["title"]}
    return None
