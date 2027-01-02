"""Maundy Thursday, fifth printing pp. 559–563."""

from itertools import product

import pytest

from ordinarium.special_maundy import OPTIONS, sequence


def test_maundy_order_and_ritual_choices():
    for values in product(*(choices for _, choices in OPTIONS.values())):
        options = dict(zip(OPTIONS, values))
        parts = sequence(options)
        keys = [p if isinstance(p, str) else p[0] for p in parts]
        text = {p[0]: p[2] for p in parts if isinstance(p, tuple)}
        assert len(keys) == len(set(keys))
        assert keys[:2] == ["entrance", "opening"]
        assert ("Silent procession" == parts[0][1]) == (
            options["special.entrance"] == "silent"
        )
        assert ("sentences" in keys) == (options["special.sentences"] == "yes")
        if "sentences" in keys:
            assert "page 560" in text["sentences"]
            assert "This is the night" not in text["sentences"]
        assert keys[keys.index("collect") : keys.index("sermon") + 1] == [
            "collect",
            "first_lesson",
            "psalm",
            "second_lesson",
            "gospel",
            "sermon",
        ]
        assert "creed" not in keys
        washing = options["special.washing"] == "yes"
        address = options["special.address"]
        expected = []
        if washing:
            if address != "no":
                expected.append("address")
                assert ("representatives" in text["address"]) == (
                    address == "representatives"
                )
            expected.append("washing")
        assert keys[keys.index("sermon") + 1 : keys.index("intercessions")] == expected
        reserve = options["special.reserve"] == "yes"
        assert ("provision" in keys) == ("reservation" in keys) == reserve
        if reserve:
            assert keys.index("provision") < keys.index("consecration")
            assert keys[keys.index("communion") + 1] == "reservation"
            assert "apart from the main sanctuary" in text["reservation"]
        assert keys.count("consecration") == keys.count("lords_prayer") == 1
        stripping = options["special.stripping"]
        assert ("stripping" in keys) == (stripping != "no")
        if stripping != "no":
            assert keys[-3:] == ["post_communion", "stripping", "departure"]
            if stripping == "psalm":
                assert "**31** And to a people yet unborn" in text["stripping"]
                assert "Glory be to the Father" not in text["stripping"]
            else:
                assert "in silence" in text["stripping"]
        assert keys[-1] == "departure"
        assert "Congregation departs in silence" in text["departure"]
        assert "blessing" not in keys and "dismissal" not in keys


@pytest.mark.parametrize("key", OPTIONS)
def test_invalid_maundy_option(key):
    with pytest.raises(ValueError):
        sequence({key: "unknown"})
