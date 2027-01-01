"""Apply a service's explicit choices without changing legacy lesson defaults."""

import re
from html import escape

from .reading_choices import selections, reading_label
from .plan_lessons import LESSON_READING_BY_KEY, format_lesson_reference_with_biblia
from .scripture import resolve_passage, SOURCES


def resolve_readings(overrides, destination, links):
    result = {}
    for key, choice in selections(overrides).items():
        if not isinstance(choice, dict) or choice.get("mode") == "omit":
            continue
        citation = choice.get("citation")
        source = choice.get("source")
        if not isinstance(citation, str) or not citation or not isinstance(source, str):
            continue
        passage = resolve_passage(citation, source, choice.get("display"), destination)
        label = SOURCES.get(source, "")
        safe = escape(" ".join(citation.split()), quote=False)
        safe = re.sub(r"([\\\[\]*_`])", r"\\\1", safe)
        ref = format_lesson_reference_with_biblia(safe, source) if links else safe
        if label:
            ref += f" ({label})"
        body = passage.text
        if passage.notice and destination in {"owner", "preview"}:
            body = f"*{passage.notice}*"
        result[key] = (ref, body)
    return result


def with_reading_text(text, ref, body):
    if not body:
        return text
    paragraphs = text.split("\n\n")
    # Keep the opening dialogue together and place the reading before its response.
    index = next(
        (
            i
            for i, p in enumerate(paragraphs)
            if p.startswith(
                ("*After each Lesson", "*At the end of the psalm", "*After the Gospel")
            )
        ),
        next((i + 1 for i, p in enumerate(paragraphs) if ref in p), len(paragraphs)),
    )
    paragraphs.insert(index, body)
    return "\n\n".join(paragraphs)


def add_extra_readings(rows, resolved, positions):
    def extra(key):
        ref, body = resolved[key]
        return dict(
            token=f"reading:{key}",
            type="reading",
            title=reading_label(key),
            detailed_title=reading_label(key),
            text=f"###### {ref}" + ("\n\n" + body if body else ""),
        )

    insertions = {}
    fallback = max(positions.values(), default=-1) + 1
    for key in resolved:
        if key in LESSON_READING_BY_KEY:
            continue
        base, _, group = key.partition(":")
        if key == "procession_gospel":
            position, order = 0, 0
        elif key == "vigil_psalm":
            position, order = positions.get("gospel", fallback), 100
        elif group.isdigit() and base in {"lesson_1", "psalm"}:
            position = positions.get(
                "lesson_1" if int(group) < 5 else "lesson_2", fallback
            )
            order = int(group) * 2 + (base == "psalm")
        else:
            continue
        insertions.setdefault(position, []).append((order, key))
    for pos in sorted(insertions, reverse=True):
        rows[pos:pos] = [extra(key) for _, key in sorted(insertions[pos])]
