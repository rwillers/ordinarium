"""Select an audience from resolved rows before HTML or document formatting."""

import re

from flask import abort
from .offices import OFFICES
from .placements import placement_title, role_for
from .reading_choices import reading_label
from .worship import classify_cue

AUDIENCES = {
    "celebrant": "Celebrant",
    "bulletin": "Congregational bulletin",
    "order": "Order of service",
    "musician": "Musician",
    "reader": "Reader",
}
# Classify by source role, but select each placement independently. Custom
# titles never imply a role or permission to distribute local wording.
PRAYERS = {
    "purity",
    "collect",
    "creed",
    "intercessions",
    "confession",
    "lords_prayer",
    "humble_access",
    "post_communion",
}
MUSIC = {
    "invitatory",
    "canticle_1",
    "canticle_2",
    "nunc_dimittis",
    "kyrie",
    "trisagion",
    "gloria",
    "sursum_corda",
    "sanctus",
    "fraction",
    "agnus_dei",
}


def audiences_for(rite):
    """A presentation label only. Frozen editions keep their audience identity."""
    return {**AUDIENCES, "celebrant": "Officiant"} if rite in OFFICES else AUDIENCES


def requested(values):
    audience = values.get("audience", "celebrant")
    if audience not in AUDIENCES:
        abort(400)
    selected = (
        values.getlist("section") if values.get("for_audience") == audience else None
    )
    return audience, selected


def _local(row):
    return (
        row["type"] == "custom"
        or row.get("house_use_content")
        or row.get("house_use_applied")
    )


def _cue(paragraph):
    match = re.fullmatch(
        r"\*([^*]+)\*|<em>([^<]+)</em>", paragraph.strip().replace(r"\*", ""), re.S
    )
    return classify_cue(match[1] or match[2]) if match else None


def _public_text(text, musician=False):
    paragraphs = []
    for paragraph in text.split("\n\n"):
        kind = _cue(paragraph)
        if kind == "direction":
            continue
        if kind == "rubric" and not (
            musician
            and re.search(r"\b(?:sung|sing|psalm|hymn|anthem|music)\b", paragraph, re.I)
        ):
            continue
        paragraphs.append(
            paragraph.replace(
                "*Or the Reader may say* **Here ends the Reading.**",
                "*Or* **Here ends the Reading.**",
            )
        )
    return "\n\n".join(paragraphs)


def filter_edition(context, audience, selected):
    """Return printable rows and owner-only inclusion controls separately."""
    choices = []
    rows = []
    included = set()
    for source in context["ordinaries"]:
        row = dict(source)
        reading = row.pop("document_reading", None)
        token = row["token"]
        role = role_for(token)
        local = _local(row)
        if audience == "reader" and not (reading or local):
            continue
        if audience != "celebrant":
            passion = token.endswith(":passion")
            vigil_lesson = token.startswith("special:vigil:lesson_")
            if reading and not passion and not vigil_lesson:
                row["title"] = reading_label(reading["key"])
            if (
                local
                or audience == "reader"
                or (audience == "bulletin" and role in PRAYERS)
            ):
                checked = token in selected if selected is not None else not local
                choices.append(
                    dict(
                        token=token,
                        checked=checked,
                        title=placement_title(token, row["title"]),
                        local=local,
                        sample=row["text"] if local else "",
                    )
                )
                if not checked:
                    continue
            if audience == "order":
                row["text"] = reading["reference"] if reading else ""
            elif audience == "musician" and not local and role not in MUSIC:
                cues = [
                    p
                    for p in row["text"].split("\n\n")
                    if _cue(p) == "rubric"
                    and re.search(r"\b(?:sung|sing|psalm|hymn|anthem|music)\b", p, re.I)
                ]
                row["text"] = "\n\n".join(
                    ([reading["reference"]] if reading else []) + cues
                )
            elif not local and not passion and not vigil_lesson:
                row["text"] = _public_text(row["text"], audience == "musician")
            if audience == "reader" and reading:
                row["reader_lesson"] = True
            if audience == "reader" and reading and not reading["full"]:
                row["text"] = (
                    "*Reference only (" + reading["source"] + ").*\n\n" + row["text"]
                )
        if reading:
            included.add(reading["key"])
        rows.append(row)
    # A transition is the next enabled heading, never an invented song or cue.
    if audience == "musician":
        for row, following in zip(rows, rows[1:]):
            if not _local(following) and not _local(row):
                row["text"] += "\n\n**Next · " + following["title"] + "**"
    result = dict(context, ordinaries=rows)
    if audience != "celebrant":
        result["title"] += " · " + AUDIENCES[audience]
    return result, choices, included
