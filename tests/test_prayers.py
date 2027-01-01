import json
import re
from io import BytesIO
from zipfile import ZipFile

import pytest

from scripts.import_prayers import APPROVED, OUTPUT, REVISION, entry


def test_edition_and_individual_clearance():
    catalog = json.loads(OUTPUT.read_text())
    assert catalog["revision"] == REVISION
    items = catalog["items"]
    assert len({item["url"] for item in items}) == len(items) == 187
    included = set()
    for item in items:
        assert item["title"] and item["source"] and item["topic"]
        match = re.fullmatch(
            r"https://occasionalprayers\.com/((?:tec1928|acna2019|davidtaylor)/\d+)\.html",
            item["url"],
        )
        key = match[1] + ".md"
        if "text" in item:
            included.add(key)
            assert item["text"].endswith("**Amen.**")
            assert key.startswith("tec1928/")
        else:
            assert key.startswith(("acna2019/", "davidtaylor/"))
    assert included == set(APPROVED)


def test_unapproved_body_never_in_catalog_even_after_a_source_change():
    source = b"---\ntitle: Prayer\nlayout: page\ntags: [Worship]\n---\nPrivate text"
    for key in ("acna2019/1.md", "davidtaylor/12.md", "tec1928/999.md"):
        item = entry(key, source)
        assert "Private text" not in json.dumps(item)
        assert "text" not in item
    with pytest.raises(ValueError, match="Source changed"):
        entry("tec1928/32.md", source)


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
