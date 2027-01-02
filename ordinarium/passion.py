"""Appointed passages and ceremonial cues, BCP pp. 555, 557–558."""

from datetime import date

from .liturgical_observances import resolve_subcycle

# Evangelist, entry, extended and shorter Passion, arrival and death.
CYCLES = {
    "A": ("Matthew", "21:1–11", "26:36–27:66", "27:1–54", "27:33", "27:50"),
    "B": ("Mark", "11:1–11a", "14:32–15:47", "15:1–39", "15:22", "15:37"),
    "C": ("Luke", "19:28–40", "22:39–23:56", "23:1–49", "23:33", "23:46"),
}
NAMES = ("reader", "narrator", "jesus", "pilate", "others")


def locked(options):
    if options.get("special.rite") in ("burial", "marriage"):
        return ("lesson_1", "psalm", "lesson_2", "gospel")
    if options.get("special.rite") == "vigil":
        return ("lesson_1", "psalm", "lesson_2", "gospel", "vigil_psalm")
    if options.get("special.rite") == "palm":
        return ("procession_gospel", "gospel", "psalm")
    if options.get("special.rite") == "friday":
        return ("gospel",)
    if options.get("special.rite") == "saturday":
        return ("psalm",)
    return ()


def appointments(options, day):
    if options.get("special.rite") in ("burial", "marriage"):
        from .special import module

        return module(options["special.rite"]).appointments(options), {}
    if options.get("special.rite") == "vigil":
        return {"lesson_2": "Romans 6:3–11", "gospel": "Matthew 28:1–10"}, {}
    if options.get("special.rite") == "saturday":
        return {
            "psalm": "Psalm "
            + options.get("special.saturday_psalm", "130").replace("-", "–")
        }, {}
    if options.get("special.rite") == "friday":
        ref = (
            "John 19:1–37"
            if options.get("special.passion") == "short"
            else "John 18:1–19:37"
        )
        return {"gospel": ref}, dict(
            evangelist="John",
            stand_at="John 19:17",
            kneel_after="John 19:30",
            assignments=assignments(options),
        )
    cycle = resolve_subcycle(date.fromisoformat(day))
    book, entry, full, short, stand, kneel = CYCLES[cycle]
    passage = short if options.get("special.passion") == "short" else full
    refs = {
        "gospel": f"{book} {passage}",
        "psalm": "Psalm " + options.get("special.psalm", "22:1-22").replace("-", "–"),
        "procession_gospel": f"{book} {entry}",
    }
    return refs, dict(
        evangelist=book,
        stand_at=f"{book} {stand}",
        kneel_after=f"{book} {kneel}",
        assignments=assignments(options),
    )


def assignments(options):
    parts = options.get("special.readers") == "parts"
    labels = (
        {
            "narrator": "Narrator",
            "jesus": "Jesus",
            "pilate": "Pilate",
            "others": "Other voices",
            "crowd": "Crowd",
        }
        if parts
        else {"reader": "Reader"}
    )
    lines = []
    for key, label in labels.items():
        name = options.get("special." + key, "Congregation" if key == "crowd" else "")
        if name:
            lines.append(f"**{label}** · {name}")
    return "  \n".join(lines)
