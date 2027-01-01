"""Build the local Occasional Prayers catalog. See docs/occasional-prayers.md."""

import argparse
import ast
from collections import Counter
import json
from pathlib import Path
import re
import subprocess
import tarfile

REVISION = "e5879685d92c2c1515f5e8fcc7a9d8e899622d87"
OUTPUT = (
    Path(__file__).resolve().parents[1] / "ordinarium/static/occasional-prayers.json"
)
# Count the pinned source pages, excluding section indexes and topic pages.
COUNTS = {
    "acna2019": 167,
    "acna2019collects": 132,
    "coe1559": 28,
    "coe1662": 19,
    "coi2004": 39,
    "davidtaylor": 10,
    "other": 12,
    "parish-devotional": 248,
    "parish-intercessory": 423,
    "parish-occasions": 265,
    "parish-sacraments": 122,
    "parish-supplementary": 99,
    "parish-year": 641,
    "potec": 148,
    "tec1928": 53,
    "tec1928collects": 107,
    "tec1979": 163,
    "tec1979collects-contemporary": 158,
    "tec1979collects-traditional": 158,
}


def metadata(raw):
    # At this revision fields use single-line scalars and simple tag lists.
    header, body = raw.decode("utf-8").removeprefix("---\n").split("\n---\n", 1)
    fields = {}
    for line in header.splitlines():
        if line.startswith(" ") or ": " not in line:
            continue
        key, value = line.split(": ", 1)
        if value.startswith('"'):
            value = json.loads(value)
        elif value.startswith("'") and value.endswith("'"):
            value = value[1:-1].replace("''", "'")
        fields[key] = value
    return fields, body.strip()


def entry(path, raw, collections):
    collection = path.split("/")[0]
    if collection not in COUNTS or not re.fullmatch(r"[a-z0-9-]+/[a-z0-9-]+\.md", path):
        raise ValueError(f"Unknown prayer: {path}")
    fields, body = metadata(raw)
    if fields["layout"] != "page" or not body:
        raise ValueError(f"Not a prayer: {path}")
    tags = fields["tags"]
    topics = (
        ast.literal_eval(tags) if tags[1:2] in ('"', "'") else tags[1:-1].split(", ")
    )
    if "collection_heading" in fields:
        topics.append(fields["collection_heading"])
    source = collections[collection]
    if collection.startswith("parish-"):
        source += " (1967), edited by Frank Colquhoun"
    if collection == "potec":
        source += " (1953), edited by J. Manning Potts"
    if collection.startswith("tec1979collects-"):
        source += ", transcribed by BCP Online"
    if collection == "davidtaylor":
        source = "Prayers for the Pilgrimage"
    return {
        "title": fields["title"],
        "collection": collection,
        "author": fields.get(
            "attribution", "W. David O. Taylor" if collection == "davidtaylor" else ""
        ),
        "source": source,
        "topic": " · ".join(dict.fromkeys(topics)),
        "url": "https://occasionalprayers.com/" + path[:-3] + ".html",
        "text": re.sub(r"<br>\n?", "  \n", body),
    }


def build(repo):
    # Read the committed tree without checking it out or extracting files.
    files = {}
    with subprocess.Popen(
        ["git", "-C", str(repo), "archive", REVISION, "--", *COUNTS],
        stdout=subprocess.PIPE,
    ) as proc:
        with tarfile.open(fileobj=proc.stdout, mode="r|") as archive:
            for member in archive:
                if member.isfile() and member.name.endswith(".md"):
                    files[member.name] = archive.extractfile(member).read()
    if proc.returncode:
        raise ValueError("Unable to read the pinned Occasional Prayers revision.")
    collections = {
        key: metadata(files.pop(f"{key}/index.md"))[0]["title"] for key in COUNTS
    }
    items = [entry(path, raw, collections) for path, raw in files.items()]
    if Counter(i["collection"] for i in items) != COUNTS:
        raise ValueError("Recheck the collection inventory before publishing.")
    items.sort(key=lambda row: (row["title"].casefold(), row["source"], row["url"]))
    labels = {
        "acna2019": "ACNA 2019 prayers",
        "acna2019collects": "ACNA 2019 collects",
        "coe1559": "Church of England 1559",
        "coe1662": "Church of England 1662",
        "coi2004": "Church of Ireland 2004",
        "davidtaylor": "W. David O. Taylor",
        "other": "Other prayers",
        "parish-year": "Parish I · Church year",
        "parish-occasions": "Parish II · Occasions",
        "parish-sacraments": "Parish III · Sacraments",
        "parish-intercessory": "Parish IV · Intercessions",
        "parish-devotional": "Parish V · Devotions",
        "parish-supplementary": "Parish VI · Supplement",
        "potec": "Prayers of the Early Church",
        "tec1928": "US 1928 prayers",
        "tec1928collects": "US 1928 collects",
        "tec1979": "US 1979 prayers",
        "tec1979collects-traditional": "US 1979 collects · Traditional",
        "tec1979collects-contemporary": "US 1979 collects · Contemporary",
    }
    return {"revision": REVISION, "collections": labels, "items": items}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    output = json.dumps(build(args.repository), ensure_ascii=False, indent=2) + "\n"
    if args.check:
        if OUTPUT.read_text(encoding="utf-8") != output:
            raise SystemExit("Prayer catalog differs from the pinned import.")
    else:
        OUTPUT.write_text(output, encoding="utf-8")
