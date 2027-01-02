"""Holy Saturday, fifth printing pp. 578–580."""

from itertools import product

import pytest

from ordinarium.special_saturday import OPTIONS, sequence


def test_holy_saturday_no_eucharist_or_doxology():
    for values in product(*(choices for _, choices in OPTIONS.values())):
        options = dict(zip(OPTIONS, values))
        parts = sequence(options)
        keys = [p if isinstance(p, str) else p[0] for p in parts]
        text = {p[0]: p[2] for p in parts if isinstance(p, tuple)}
        expected = [
            "saturday_collect",
            "first_lesson",
            "psalm",
            "second_lesson",
            "reading",
        ]
        if options["special.homily"] == "yes":
            expected.append("homily")
        assert keys == expected + ["anthem", "saturday_prayer", "grace"]
        assert all(text.values())
        assert ("Creator of heaven" in text["saturday_collect"]) == (
            options["special.saturday_collect"] == "creator"
        )
        assert "gospel_reference" in text["reading"]
        assert "Man born of woman" in text["anthem"]
        assert "through the pain of death, fall away from you." in text["anthem"]
        prayer = text["saturday_prayer"]
        assert ("Our Father in heaven" in prayer) == (
            options["special.saturday_prayer"] == "contemporary"
        )
        assert "deliver us from evil." in prayer and "Amen." in prayer
        assert "For thine" not in prayer and "For the kingdom" not in prayer
        assert "be with us all evermore" in text["grace"]


def test_page_579_psalm_selection():
    assert list(OPTIONS["special.saturday_psalm"][1]) == ["130", "31:1-6"]
    with pytest.raises(ValueError):
        sequence({"special.saturday_psalm": "88"})


@pytest.mark.parametrize("key", OPTIONS)
def test_invalid_saturday_option(key):
    with pytest.raises(ValueError):
        sequence({key: "unknown"})
