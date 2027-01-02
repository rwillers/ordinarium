"""New Coverdale selections, using the verse numbers of the 2019 BCP."""

from functools import lru_cache
import json
from pathlib import Path
import re

GLORIA = (
    "Glory be to the Father, and to the Son, and to the Holy Spirit; *  \n"
    "as it was in the beginning, is now, and ever shall be, world without end. Amen."
)
INVALID = "Choose a psalm from 1 to 150 and check the verse numbers."


@lru_cache(maxsize=1)
def corpus():
    return json.loads(
        Path(__file__).with_name("coverdale.json").read_text(encoding="utf-8")
    )


def portions(citation):
    """Commas continue a verse list after a colon. Semicolons start a new psalm."""
    if not isinstance(citation, str) or len(citation) > 240:
        raise ValueError(INVALID)
    value = re.sub(r"^(?:psalms?|ps\.?)\s+", "", citation.strip(), flags=re.I)
    if value.startswith("(") and value.endswith(")"):
        value = value[1:-1]
    selected = {}
    total = 0
    for group in value.split(";"):
        current = None
        for part in group.split(","):
            match = re.fullmatch(
                r"\s*(?:([0-9]{1,3})\s*:\s*)?([0-9]{1,3})(?:\s*[-–—]\s*([0-9]{1,3}|end))?\s*",
                part,
            )
            if not match:
                raise ValueError(INVALID)
            book, start, end = match.groups()
            if book:
                current = book
            number = current or start
            verses = corpus().get(number)
            if not verses or (not current and end):
                raise ValueError(INVALID)
            lo = int(start) if current else 1
            hi = len(verses) if not current or end == "end" else int(end or start)
            if hi > len(verses):
                raise ValueError(
                    f"Psalm {number} ends at verse {len(verses)} in the New Coverdale Psalter. Choose a custom range or show the reference."
                )
            if not 1 <= lo <= hi:
                raise ValueError(INVALID)
            if number in selected and number != next(reversed(selected)):
                raise ValueError("Keep selections from the same psalm together.")
            chosen = selected.setdefault(number, [])
            if chosen and lo <= chosen[-1]:
                raise ValueError("Choose non-overlapping verses in order.")
            total += hi - lo + 1
            if total > 200:
                raise ValueError("Choose up to 200 verses or use the reference.")
            chosen.extend(range(lo, hi + 1))
    return selected


def psalm_text(citation, *, gloria=None):
    groups = portions(citation)
    blocks = []
    for number, indices in groups.items():
        verses = corpus()[number]
        if len(groups) > 1:
            blocks.append(f"**Psalm {number}**")
        for i in indices:
            left, right = verses[i - 1].split(" * ", 1)
            blocks.append(f"**{i}** {left} *  \n{right}")
        if gloria == "each":
            blocks.append(GLORIA)
    if gloria == "end":
        blocks.append(GLORIA)
    return "\n\n".join(blocks)
