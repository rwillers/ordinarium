import json
from collections import Counter
import re
from io import BytesIO
from zipfile import ZipFile

import pytest

from scripts.import_prayers import COUNTS, OUTPUT, REVISION, entry


def test_complete_edition_and_source_metadata():
    catalog = json.loads(OUTPUT.read_text())
    assert catalog["revision"] == REVISION
    items = catalog["items"]
    assert len({item["url"] for item in items}) == len(items) == 2992
    assert len(catalog["collections"]) == 19
    assert Counter(item["collection"] for item in items) == COUNTS
    indexed = {}
    for item in items:
        assert item["title"] and item["source"] and item["text"].strip()
        assert "<br>" not in item["text"]
        match = re.fullmatch(
            r"https://occasionalprayers\.com/([a-z0-9-]+)/([a-z0-9-]+)\.html",
            item["url"],
        )
        assert match[1] == item["collection"]
        indexed[match[1] + "/" + match[2]] = item
    assert indexed["other/altar-prayer"]["author"] == "Ryan Willers"
    assert indexed["davidtaylor/12"]["author"] == "W. David O. Taylor"
    assert indexed["acna2019/109"]["author"] == "Lancelot Andrewes"
    assert indexed["acna2019/109"]["text"].endswith("**Amen.**")
    assert indexed["parish-sacraments/960"]["text"].endswith("our Lord.")
    assert "*N.* and *N.*" in indexed["parish-sacraments/960"]["text"]
    assert "  \n" in indexed["other/donne-bring-us"]["text"]
    assert "Adapted" in indexed["potec/11"]["text"]
    assert any(item["author"].endswith("*") for item in items)
    assert indexed["tec1928collects/1"]["title"] == "The First Sunday in Advent"


def test_unlisted_collections_and_non_prayer_files_are_rejected():
    with pytest.raises(ValueError, match="Unknown prayer"):
        entry("private/1.md", b"", {})
    with pytest.raises(ValueError, match="Not a prayer"):
        entry("tec1928/index.md", b"---\nlayout: index\n---\n", {})


def test_saved_copy_renders_independently_of_catalog(
    app, auth_client, service_factory, monkeypatch, tmp_path
):
    client, owner = auth_client
    service_factory(owner, 102, service_date="2027-03-07")
    prayer = next(
        p
        for p in json.loads(OUTPUT.read_text())["items"]
        if p["url"].endswith("tec1928/15.html")
    )
    text = (
        prayer["text"]
        + "\n\n"
        + prayer["source"]
        + " · [Occasional Prayers]("
        + prayer["url"]
        + ")"
    )
    response = client.post(
        "/service/102/custom-element",
        data=dict(title=prayer["title"], text=text, autosave="1"),
    )
    assert response.json["text"] == text
    (tmp_path / OUTPUT.name).write_text('{"items":[]}')
    monkeypatch.setattr(app, "static_folder", str(tmp_path))
    share = client.post("/service/102/share").json["share_url"]
    for result in (client.get("/service/102/view"), app.test_client().get(share)):
        assert "moderate rain and showers" in result.text
        assert "<strong>Amen.</strong>" in result.text
        assert prayer["source"] in result.text
        assert prayer["url"] in result.text
        assert "data-prayers" not in result.text
    word = client.get("/service/102/export.docx")
    assert word.status_code == 200
    with ZipFile(BytesIO(word.data)) as doc:
        content = doc.read("word/document.xml").decode()
        assert "moderate rain and showers" in content
        assert prayer["source"] in content
