"""Store reading decisions alongside legacy citation strings, never passage text."""

from datetime import date
from .scripture_activation import web_retired

from .liturgical_calendar import resolve_observance
from .plan_lessons import (
    LESSON_KEY_BY_READING,
    _build_lesson_reading_options,
    _format_lesson_reference,
)
from .user_settings import BIBLE_TRANSLATION_OPTIONS

KEYS = {**LESSON_KEY_BY_READING, 0: "procession_gospel", 4: "vigil_psalm"}
LABELS = {
    "lesson_1": "First lesson",
    "psalm": "Psalm",
    "lesson_2": "Second lesson",
    "gospel": "Gospel",
    "procession_gospel": "Procession Gospel",
    "vigil_psalm": "Vigil psalm",
}
SOURCES = (*BIBLE_TRANSLATION_OPTIONS, "NEW_COVERDALE")


def selections(overrides):
    saved = (overrides or {}).get("_readings")
    return dict(saved) if isinstance(saved, dict) else {}


def available_choices(service_date, observance_handle):
    try:
        day = date.fromisoformat(service_date)
    except (TypeError, ValueError):
        return {}
    observance = resolve_observance(day, observance_handle)
    if not observance:
        return {}
    rows = _build_lesson_reading_options(
        list(observance.propers), observance.subcycle, extended=True
    )
    choices = {}
    for number, items in rows.items():
        for item in items:
            key = KEYS.get(number, f"unmapped:{number}")
            if item["optional"] and item["group"]:
                key += ":" + str(item["group"])
            long = _format_lesson_reference(dict(item, reference_short=None))
            short = _format_lesson_reference(item)
            choices.setdefault(key, []).append(
                dict(
                    id=item["id"],
                    long=long,
                    short=short if short != long else None,
                    optional=item["optional"],
                    group=item["group"],
                    note=None if item["note"] == "_" else item["note"],
                )
            )
    return choices


def reading_label(key):
    base, _, group = key.partition(":")
    if group and base in ("lesson_1", "psalm"):
        return f"{group} · " + ("Lesson" if base == "lesson_1" else "Response")
    return LABELS.get(key, "Unmapped reading")


def extra_readings(choices, saved):
    rows = []
    for key in dict.fromkeys([*choices, *saved]):
        if key in LESSON_KEY_BY_READING.values():
            continue
        options = choices.get(key, [])
        first = options[0] if options else {}
        rows.append(
            dict(
                key=key,
                label=reading_label(key),
                note=first.get("note"),
                citation=first.get("short") or first.get("long"),
                group=int(first.get("group") or 99),
                missing=not options or key.startswith("unmapped:"),
            )
        )
    return sorted(rows, key=lambda row: (row["group"], row["key"]))


def update_reading(service, key, patch):
    """Derive the citation from this service's actual lectionary row on every write."""
    overrides = dict(service.get("lesson_overrides") or {})
    choices = available_choices(service["service_date"], service["observance_handle"])
    saved = selections(overrides)
    if (
        not isinstance(key, str)
        or key.startswith("unmapped:")
        or (
            key not in LESSON_KEY_BY_READING.values()
            and key not in choices
            and key not in saved
        )
    ):
        raise ValueError("Choose a reading for this service.")
    source, display = patch.get("source"), patch.get("display")
    portion, mode = patch.get("portion"), patch.get("mode")
    if (
        source not in SOURCES
        or display not in ("reference", "full")
        or portion not in ("long", "short")
    ):
        raise ValueError("Choose a valid translation, portion and display.")
    if source == "WEB" and web_retired() and saved.get(key, {}).get("source") != "WEB":
        raise ValueError("World English Bible is unavailable for new readings.")
    if display == "full" and source not in ("WEB", "NEW_COVERDALE"):
        raise ValueError("Only references are available for this edition.")
    item_id = None
    if mode == "omit" and key not in LESSON_KEY_BY_READING.values():
        citation = ""
    elif mode == "custom":
        citation = patch.get("custom_passage")
        if (
            not isinstance(citation, str)
            or not citation.strip()
            or len(citation) > 240
            or portion != "long"
        ):
            raise ValueError("Enter a reference of up to 240 characters.")
        citation = citation.strip()
    elif mode in ("default", "canonical"):
        options = choices.get(key, [])
        item = next(
            (o for o in options if str(o["id"]) == str(patch.get("appointment_id"))),
            None,
        )
        if not item or not item[portion] or (mode == "default") != (item == options[0]):
            raise ValueError(
                "That passage is unavailable. Choose an appointed passage or enter a reference."
            )
        item_id, citation = item["id"], item[portion]
    else:
        raise ValueError("Select an available reading.")
    if source == "NEW_COVERDALE" and (
        key.split(":")[0] not in ("psalm", "vigil_psalm")
        or not citation.lower().startswith(("psalm ", "psalms ", "ps "))
    ):
        raise ValueError("Choose the New Coverdale Psalter only for a psalm.")
    if source == "NEW_COVERDALE" and display == "full":
        from .psalter import portions

        portions(citation)
    saved[key] = dict(
        citation=citation,
        source=source,
        display=display,
        portion=portion,
        mode=mode,
        appointment_id=item_id,
    )
    overrides["_readings"] = saved
    if citation:
        overrides[key] = citation
    else:
        overrides.pop(key, None)
    return overrides


def remove_selection(overrides, key):
    saved = selections(overrides)
    saved.pop(key, None)
    if saved:
        overrides["_readings"] = saved
    else:
        overrides.pop("_readings", None)
