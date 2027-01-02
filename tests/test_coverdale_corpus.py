"""Fifth printing, pp. 270–467. See scripts/import_coverdale.py for verification."""

from hashlib import sha256
import json
from pathlib import Path


def test_complete_new_coverdale():
    source = Path(__file__).resolve().parents[1] / "ordinarium" / "coverdale.json"
    text = source.read_text(encoding="utf-8")
    psalms = json.loads(text)
    assert list(psalms) == [str(n) for n in range(1, 151)]
    assert all(psalms.values())
    assert sum(map(len, psalms.values())) == 2512
    assert len(psalms["119"]) == 176
    assert all(v.count(" * ") == 1 for verses in psalms.values() for v in verses)
    assert psalms["23"][0] == "The Lord is my shepherd; * therefore I can lack nothing."
    assert sha256(text.encode()).hexdigest() == (
        "0ba17add66a656e16c8c723142f2521f3ae52bb77447cc0c159823fb060eebe3"
    )
