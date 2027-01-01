"""Stable positions for the online and downloaded service readers."""

from collections import Counter
from hashlib import sha256
import json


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
        content.append(
            [row["reader_token"], row["title"], row.get("detailed_title"), row["text"]]
        )
    # Exclude the generation time. House-use changes can alter the resolved
    # wording without advancing the planner's service revision.
    return sha256(json.dumps(content, ensure_ascii=False).encode()).hexdigest()
