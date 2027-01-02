"""Destination-specific Scripture policy. Never put provider responses into saved services."""

from dataclasses import dataclass
from functools import lru_cache
import gzip
import json
from pathlib import Path
import re

import zlib
import requests

from .psalter import psalm_text
from .plan_lessons import _parse_lesson_reference_text

SOURCES = {
    "WEB": "World English Bible",
    "ESV": "ESV",
    "NRSV": "NRSV",
    "NIV": "NIV",
    "NEW_COVERDALE": "New Coverdale Psalter",
}
FULL_TEXT = {
    "NEW_COVERDALE": frozenset(
        {"owner", "preview", "share", "print", "pdf", "word", "offline"}
    ),
    "WEB": frozenset({"owner", "preview", "share", "print", "pdf", "word", "offline"}),
}


class PassageLimit(ValueError):
    pass


MISSING = "Check the book and verse range or use the reference."


@dataclass(frozen=True)
class Passage:
    citation: str
    source: str
    text: str = ""
    notice: str = ""


@lru_cache(maxsize=1)
def _edition():
    with gzip.open(
        Path(__file__).with_name("web.json.gz"), "rt", encoding="utf-8"
    ) as stream:
        return json.load(stream)


def _web(citation):
    book, ref = _parse_lesson_reference_text(citation)
    if not book or not ref:
        return ""
    index = _edition()
    name = book.lower().rstrip(".")
    name = re.sub(r"^(i{1,3})\s+", lambda m: str(len(m[1])) + " ", name)
    name = {
        "psalm": "psalms",
        "ps": "psalms",
        "wisdom": "wisdom of solomon",
        "zech": "zechariah",
    }.get(name, name)
    chapters = index[index[name]]
    result = []
    chapter = None
    for segment in ref.replace("–", "-").replace(" ", "").split(","):
        match = re.fullmatch(
            r"(?:(\d{1,3}):)?(\d{1,3})(?:-(?:(\d{1,3}):)?(\d{1,3}))?", segment
        )
        if not match:
            return ""
        start, first, end, last = match.groups()
        if not start and not chapter and len(chapters) > 1:
            if last or len(ref.split(",")) > 1:
                return ""
            start, first, last = first, "1", str(max(map(int, chapters[first])))
        chapter = start or chapter or "1"
        end = end or chapter
        if int(end) < int(chapter):
            return ""
        for number in range(int(chapter), int(end) + 1):
            verses = chapters[str(number)]
            low = int(first) if number == int(chapter) else 1
            high = int(last or first) if number == int(end) else max(map(int, verses))
            if high - low + 1 + len(result) > 200:
                raise PassageLimit
            if high < low:
                return ""
            for n in range(low, high + 1):
                text = verses[str(n)]
                if not text:
                    return ""
                label = (
                    f"{number}:{n}"
                    if n == low and result and number != previous
                    else str(n)
                )
                result.append(f"{label} {text}")
                previous = number
        chapter = end
    return "\n\n".join(result)


def resolve_passage(citation, source, display, destination):
    if display != "full":
        return Passage(citation, source)
    if destination not in FULL_TEXT.get(source, ()):
        return Passage(
            citation,
            source,
            notice=f"Only the reference is available for {SOURCES.get(source, 'this edition')} in this format.",
        )
    try:
        if source == "NEW_COVERDALE":
            body = psalm_text(citation)
        else:
            body = _web(citation) if source == "WEB" and len(citation) <= 180 else ""
    except PassageLimit:
        return Passage(
            citation, source, notice="Choose up to 200 verses or use the reference."
        )
    except (OSError, EOFError, zlib.error, json.JSONDecodeError):
        return Passage(
            citation,
            source,
            notice="We couldn’t load the reading. Try again or use the reference.",
        )
    except (KeyError, ValueError, TypeError):
        body = ""
    return Passage(citation, source, body, "" if body else MISSING)


def fetch_esv_preview(key, approved_passages, token):
    """Request a server-approved appointment through the metered Worker gateway."""
    if not token or key not in approved_passages:
        return ""
    query, canonical, expected = approved_passages[key]
    try:
        with requests.get(
            "https://api.esv.org/v3/passage/text/",
            headers={"Authorization": f"Token {token}"},
            params={
                "q": query,
                "include-headings": "false",
                "include-verse-numbers": "true",
                "include-first-verse-numbers": "true",
                "include-footnotes": "false",
                "include-short-copyright": "true",
                "include-passage-references": "false",
                "line-length": "0",
            },
            timeout=(2, 4),
            allow_redirects=False,
            stream=True,
        ) as response:
            if response.status_code != 200:
                return ""
            raw = bytearray()
            for chunk in response.iter_content(4096):
                if len(raw) + len(chunk) > 65536:
                    return ""
                raw.extend(chunk)
            data = json.loads(raw)
            if (
                not isinstance(data, dict)
                or str(data.get("canonical")).replace("–", "-") != canonical
            ):
                return ""
            lines = data.get("passages")
            if (
                isinstance(lines, list)
                and len(lines) == 1
                and isinstance(lines[0], str)
                and lines[0].strip().endswith("(ESV)")
            ):
                body = lines[0].strip()[:-5].strip()
                parts = re.split(r"\[(\d+)\]", body)
                if (
                    expected
                    and [int(n) for n in parts[1::2]] == list(expected)
                    and all(t.strip() for t in parts[2::2])
                ):
                    return lines[0].strip()
    except (requests.RequestException, ValueError):
        pass
    return ""
