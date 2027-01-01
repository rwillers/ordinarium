"""Stable positions for the online and downloaded service readers."""

from collections import Counter
from hashlib import sha256
import json
import re

from markupsafe import Markup


SECTION_NAMES = {
    "The Lessons (1)": "First lesson",
    "The Lessons (Psalter)": "Psalm",
    "The Lessons (2)": "Second lesson",
    "The Lessons (Gospel)": "Gospel",
}


def prepare_reader(context):
    """Identify repeated sections without storing their text on the device."""
    counts = Counter()
    content = [
        context.get(key) for key in ("title", "rite", "service_title", "service_date")
    ]
    for row in context["ordinaries"]:
        token = row["token"]
        counts[token] += 1
        row["reader_token"] = f"{token}#{counts[token]}"
        name = row.get("detailed_title") or row["title"]
        row["reader_title"] = SECTION_NAMES.get(name, name)
        # Offline references omit the online Bible link but keep its wording.
        wording = re.sub(
            r"\[([^\]\n]+)\]\(https://biblia\.com/books/[^)\s]+\)", r"\1", row["text"]
        )
        content.append(
            [row["reader_token"], row["title"], row.get("detailed_title"), wording]
        )
    # Exclude the generation time. House-use changes can alter the resolved
    # wording without advancing the planner's service revision.
    return sha256(json.dumps(content, ensure_ascii=False).encode()).hexdigest()


_ROLE_LABELS = {
    "Celebrant",
    "People",
    "Celebrant and People",
    "Reader",
    "Deacon",
    "Officiant",
    "Officiant and People",
    "Priest",
    "Bishop",
    "All",
    "or",
    "or this",
}


def classify_cue(text):
    """Recognize liturgical labels and directions, leaving unknown text visible."""
    text = " ".join(text.split())
    if text in _ROLE_LABELS:
        return "role"
    if (
        text.startswith(
            (
                "The Celebrant ",
                "The Priest ",
                "The Bishop ",
                "The Officiant ",
                "After Communion, the Celebrant ",
                "Facing the People, the Celebrant ",
                "At the following words concerning the bread",
                "If the consecrated Bread ",
            )
        )
        or "the Celebrant " in text
        or "The Celebrant " in text
    ):
        return "direction"
    if (
        text.startswith(
            (
                "A Deacon ",
                "A citation ",
                "A hymn, psalm",
                "A period of silence",
                "A psalm, hymn",
                "Additional petitions ",
                "Additional prayers ",
                "After each Lesson",
                "After the Gospel",
                "All standing, ",
                "At the end of the psalm",
                "Celebrant and People together ",
                "During the Offertory",
                "During the ministration ",
                "From the Easter Vigil",
                "In Lent, ",
                "Officiant and People together",
                "One or more Lessons",
                "Silence ",
                "The Bread and Cup ",
                "The Deacon ",
                "The Deacon, ",
                "The Gloria ",
                "The Ministers ",
                "The People ",
                "The following or ",
                "Then follows ",
                "Then may be ",
                "Then the Ministers ",
            )
        )
        or text == "Silence"
    ):
        return "rubric"
    return None


def reader_cues(html, row):
    """Mark full canonical cues after Markdown has separated speech from directions."""
    if (
        not row.get("reader_token")
        or row.get("type") in ("custom", "reading")
        or row.get("house_use_content")
    ):
        return html

    def tag(match):
        kind = classify_cue(match[1])
        # Mixed paragraphs must retain both a speaker label and the words
        # following it, even when the speaker label is an instruction.
        if not kind or (kind != "role" and not match[2]):
            return match[0]
        return match[0].replace("<p>", f'<p data-reader-cue="{kind}">', 1)

    return Markup(re.sub(r"<p><em>([^<]+)</em>(</p>)?", tag, str(html)))
