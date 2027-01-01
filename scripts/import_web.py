"""Rebuild the public-domain World English Bible verse index from pinned USFX."""

import gzip
import hashlib
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

DIGEST = "5ffa2626f170a109a4a96afc90775c06f0821cb4ba81ed34e63663e085708d68"


def index(data):
    if hashlib.sha256(data).hexdigest() != DIGEST:
        raise ValueError("Unexpected source edition")
    result = {}
    for book in ET.fromstring(data).findall("book"):
        if book.get("id") in {"FRT", "GLO"}:
            continue
        chapters = {}
        for key in [book.get("id"), book.findtext("toc[@level='2']")]:
            if key:
                result[key.strip().lower()] = book.get("id")
        result[book.get("id")] = chapters
        parts = None

        def walk(node):
            nonlocal parts
            if node.tag == "c":
                chapters[node.get("id")] = {}
            elif node.tag == "v":
                parts = []
                verse = node.get("id")
                chapters[next(reversed(chapters))][verse] = parts
            elif node.tag == "ve":
                parts = None
            elif node.tag not in {"x", "f", "vp"}:
                if parts is not None:
                    parts.append(node.text or "")
                for child in node:
                    walk(child)
                    if parts is not None:
                        parts.append(child.tail or "")

        walk(book)
        for verses in chapters.values():
            for key, pieces in verses.items():
                verses[key] = " ".join("".join(pieces).split())
    return result


if __name__ == "__main__":
    data = index(Path(sys.argv[1]).read_bytes())
    output = Path(__file__).resolve().parents[1] / "ordinarium" / "web.json.gz"
    output.write_bytes(
        gzip.compress(json.dumps(data, ensure_ascii=False).encode(), mtime=0)
    )
