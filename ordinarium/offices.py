"""Daily Office capabilities and appointments shared by review and service views."""

from datetime import date

MORNING = "Morning Prayer"
EVENING = "Evening Prayer"
COMPLINE = "Compline"
DAILY = (MORNING, EVENING)
OFFICES = (*DAILY, COMPLINE)

# A partially populated text catalogue must not make a rite selectable.
ENABLED_OFFICES = OFFICES


def office_title(rite, observance):
    name = observance and (observance.name or observance.alternative_name)
    return f"{rite} · {name}" if name else rite


def appointed(rite, day: date, options, handle=None):
    """Resolve a local civil date. Never carry a template's date into a new plan."""
    from .office_lectionary import appointments

    if rite == COMPLINE:
        from .compline import compline_readings

        return compline_readings(day, options)
    if rite not in DAILY:
        raise ValueError("Choose Morning Prayer or Evening Prayer.")
    result = appointments(
        day,
        "morning" if rite == MORNING else "evening",
        lesson_cycle=options.get("office.lessons", "one-year"),
        psalm_cycle=options.get("office.psalms", "60-day"),
        split=options.get("office.distribution") != "both",
    )
    use_sunday = (
        day.weekday() == 6
        and rite == MORNING
        and options.get("office.principal") == "yes"
    )
    use_holy_day = day.weekday() != 6 and options.get("office.holy_day") == "yes"
    if use_holy_day:
        from .liturgical_calendar import resolve_observance

        observed = resolve_observance(day, handle)
        use_holy_day = observed and observed.style in ("Principal", "Major")
    if use_sunday or use_holy_day:
        from .plan_lessons import _resolve_lesson_references

        proper = _resolve_lesson_references(day.isoformat(), handle)
        # Easter VI, Year B. The existing short citation uses other numbering.
        # New Coverdale follows the fifth printing, p. 724.
        if proper["psalm"] == "Psalm (33:1-8,18-22)":
            proper["psalm"] = "Psalm (33:1-8,17-21)"
        pair = options.get("office.pair")
        if pair not in ("lesson_1,gospel", "lesson_2,gospel"):
            pair = "lesson_1,lesson_2"
        pair = pair.split(",")
        if proper["psalm"] and all(proper.get(key) for key in pair):
            return {
                "psalm": proper["psalm"],
                "lesson_1": proper[pair[0]],
                "lesson_2": proper[pair[1]],
            }
        raise ValueError(
            "The selected psalm and lessons are unavailable. Choose another pair or use the Daily Office readings."
        )
    if result["abbreviation"] and options.get("office.short") == "short":
        result["lessons"][0] = result["abbreviation"]
    return {
        "psalm": ", ".join(result["psalms"]),
        **{f"lesson_{i}": ref for i, ref in enumerate(result["lessons"], 1)},
    }


def readings(rite, day, options, handle=None):
    from .psalter import portions
    import re

    refs = appointed(rite, day, options, handle)
    for key, field in (
        ("lesson_1", "first"),
        ("lesson_2", "second"),
        ("psalm", "psalm_selection"),
    ):
        value = options.get("office." + field)
        if value:
            if key == "psalm":
                portions(value)
            elif not re.fullmatch(r"[\w .,:;–—()’-]+", value) or not re.search(
                r"\d", value
            ):
                raise ValueError("Enter a Scripture reference such as Isaiah 40:1–11.")
            refs[key] = value
    return refs


def preview_choices(rite, day, options, handle):
    from .esv_preview import appointment
    from hashlib import sha256

    try:
        refs = appointed(rite, day, options, handle)
    except ValueError:
        return {}
    return {
        key: [dict(id=sha256(ref.encode()).hexdigest()[:16], long=ref, short=None)]
        for key, field in (("lesson_1", "first"), ("lesson_2", "second"))
        if not options.get("office." + field)
        and (ref := refs.get(key))
        and appointment(ref)
    }


def review_office(row):
    payload = row["payload"]
    source = row["source"] or {}

    def copied(field):
        return source.get(field, {}) if field in row["fields"] else {}

    options = copied("service_option_values")
    overrides = {
        key: options.get("office." + name)
        for key, name in (
            ("psalm", "psalm_selection"),
            ("lesson_1", "first"),
            ("lesson_2", "second"),
        )
    }
    try:
        refs = readings(
            payload["rite"], row["day"], options, payload["observance_handle"]
        )
    except ValueError:
        row["errors"].append("Check the date and the readings in Office settings.")
        refs = {}
    labels = {
        "psalm": "Psalms",
        "lesson_1": "Short reading" if payload["rite"] == COMPLINE else "First lesson",
        "lesson_2": "Second lesson",
    }
    row["texts"] = [
        (labels[key], overrides.get(key) or ref, bool(overrides.get(key)))
        for key, ref in refs.items()
    ]
    row["exception"] = bool(
        row["errors"]
        or len(row["options"]) > 1
        or row.get("rules")
        or any(not value or explicit for _, value, explicit in row["texts"])
    )
