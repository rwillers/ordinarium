"""Build the local Occasional Prayers catalog. See docs/occasional-prayers.md."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess

REVISION = "e5879685d92c2c1515f5e8fcc7a9d8e899622d87"
OUTPUT = (
    Path(__file__).resolve().parents[1] / "ordinarium/static/occasional-prayers.json"
)
COLLECTIONS = {
    "tec1928": "The Episcopal Church (US), Book of Common Prayer (1928)",
    "acna2019": "Anglican Church in North America, Book of Common Prayer (2019)",
    "davidtaylor": "Prayers for the Pilgrimage",
}
# Pin each reviewed file including metadata, not just the edition.
APPROVED = {
    "tec1928/6.md": "4cbb125ef7cb6a90d17bb0e9fca4cb28dddf1cff695651ae54eaede1be5686fd",
    "tec1928/15.md": "4a6b14601a63528887c526f0f7a179b117d8691bdec36410ca67b6cc4f311669",
    "tec1928/23.md": "00c1274cad9cc39b57d2c77dd15a4ea5c0ab07acd599d6dd846624461efced9d",
    "tec1928/25.md": "c6c5bfcb82cf8f1228c7106eea79bdbcecb2854cc4526a9ff9ac2f7ac656fcb6",
    "tec1928/27.md": "938bf3acd29b0f4f4d812270e3548012ecfb0dd42d9b20d787d6e5ed2c58f4ed",
    "tec1928/28.md": "17beb44a24356aefb0c23bf82acbac57538a0187f6520a6f7062728b31f11bc5",
    "tec1928/32.md": "ee142acefdfe76b323196fd2cbd2b52179bd1eaa5106405fbe2435885cfdcd9d",
    "tec1928/33.md": "b038e60cdf6a2470fe653e353cd91ce572e1743b75b9b58f65fb53359717236b",
    "tec1928/34.md": "ec46c514f85970f46b1cd53e73d32b933bf1c35b3ab9882bc6d37864ca26e906",
    "tec1928/44.md": "b56d3cbe73bdc5e4cb479b11beca4c6c346ced532ba172e2f9d616e49b36379f",
}


def entry(path, raw):
    collection, number = path[:-3].split("/")
    if collection not in COLLECTIONS or not number.isdecimal():
        raise ValueError(f"Unknown prayer: {path}")
    # These pinned files use simple, single-line metadata and one topic.
    header, body = raw.decode("utf-8").removeprefix("---\n").split("\n---\n", 1)
    fields = dict(line.split(": ", 1) for line in header.splitlines() if ": " in line)
    if fields["layout"] != "page":
        raise ValueError(f"Not a prayer: {path}")
    item = {
        "title": fields["title"],
        "author": fields.get(
            "attribution", "W. David O. Taylor" if collection == "davidtaylor" else ""
        ),
        "source": COLLECTIONS[collection],
        "topic": fields["tags"].strip("[]'"),
        "url": "https://occasionalprayers.com/" + path[:-3] + ".html",
    }
    if path in APPROVED:
        if sha256(raw).hexdigest() != APPROVED[path]:
            raise ValueError(f"Source changed. Recheck the text and rights for {path}.")
        item["text"] = body.strip()
    return item


def build(repo):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(repo), *args])

    paths = (
        git("ls-tree", "-r", "--name-only", REVISION, "--", *COLLECTIONS)
        .decode()
        .splitlines()
    )
    selected = [
        path
        for path in paths
        if path in APPROVED
        or re.fullmatch(r"(?:acna2019|davidtaylor)/[0-9]+\.md", path)
    ]
    if APPROVED.keys() - set(selected):
        raise ValueError("Missing approved prayers.")
    items = [entry(path, git("show", f"{REVISION}:{path}")) for path in selected]
    items.sort(
        key=lambda row: ("text" not in row, row["title"].casefold(), row["source"])
    )
    return {"revision": REVISION, "items": items}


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
