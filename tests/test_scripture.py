from unittest.mock import MagicMock
import json

import pytest

from ordinarium import scripture as s


@pytest.mark.parametrize("source", ["ESV", "NEW_COVERDALE", "NRSV", "NIV", "unknown"])
def test_no_implied_rights(source, monkeypatch):
    monkeypatch.setattr(s, "_edition", lambda: pytest.fail("wrong edition"))
    for channel in (
        "owner",
        "preview",
        "share",
        "pdf",
        "print",
        "word",
        "offline",
        "history",
        "search",
        "pco",
    ):
        passage = s.resolve_passage("Psalm 23", source, "full", channel)
        assert passage.citation == "Psalm 23" and passage.notice and not passage.text


def test_web_passages():
    for ref, expected in [
        ("Psalm (23)", "Yahweh is my shepherd"),
        ("John 3:16–17", "For God so loved"),
        ("Zechariah (14:3-9)", "3 Then"),
        ("John 1:1,3", "3 All things"),
        ("John 1:51-2:1", "2:1 The third day"),
    ]:
        assert expected in s.resolve_passage(ref, "WEB", "full", "owner").text
    for ref in [
        "John 3:16-99",
        "John 3:16a",
        "John 1:1,999",
        "John 3:5-2",
        "Unknown 2",
        "Psalm 22:1-3,",
    ]:
        assert s.resolve_passage(ref, "WEB", "full", "preview").notice == s.MISSING
    for channel in ("pco", "history", "search", "unrecognized"):
        assert not s.resolve_passage("John 3:16", "WEB", "full", channel).text
    assert not s.resolve_passage("Psalm 23", "WEB", "reference", "owner").text


def test_provider_boundary(monkeypatch, caplog):
    get = MagicMock()
    monkeypatch.setattr(s.requests, "get", get)

    def fetch(key="a"):
        return s.fetch_esv_preview(key, {"a": ("John 1:1", "John 1:1", [1])}, "private")

    assert not fetch("b") and not get.called
    resp = get.return_value.__enter__.return_value
    resp.status_code = 200
    for payload in (
        b"x" * 65537,
        b"{}",
        b"[]",
        b'{"canonical":"John 1:1","passages":["partial"]}',
    ):
        resp.iter_content.return_value = [payload]
        assert not fetch()
    resp.iter_content.return_value = [
        json.dumps(dict(canonical="John 1:1", passages=["[1] fixture (ESV)"])).encode()
    ]
    assert fetch() == "[1] fixture (ESV)"
    assert not get.call_args.kwargs["allow_redirects"]
    get.side_effect = s.requests.Timeout()
    assert not fetch()
    assert "private" not in caplog.text


def test_export_and_missing_index(monkeypatch):
    for destination in ("share", "pdf", "word", "print"):
        assert s.resolve_passage("Psalm 23", "WEB", "full", destination).text
    assert "200" in s.resolve_passage("Genesis 1:1-12:1", "WEB", "full", "owner").notice

    def missing():
        raise OSError

    monkeypatch.setattr(s, "_edition", missing)
    assert "Try again" in s.resolve_passage("Psalm 23", "WEB", "full", "owner").notice
