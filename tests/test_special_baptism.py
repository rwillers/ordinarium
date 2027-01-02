"""BCP pp. 161–173, public Baptism outside the Easter Vigil."""

from itertools import product

import pytest

from ordinarium import special_baptism as rite
from ordinarium.placements import RITES
from ordinarium.special import AST


def plan(**fields):
    options = {"special.baptism_" + key: value for key, value in fields.items()}
    rows = rite.sequence(options)
    keys = [row if isinstance(row, str) else row[0] for row in rows]
    assert len(keys) == len(set(keys))
    assert all(row in RITES[AST].roles.values() for row in rows if isinstance(row, str))
    text = {row[0]: row[2] for row in rows if isinstance(row, tuple)}
    assert all("{leader}" not in body for body in text.values())
    return keys, text


def test_appointed_order():
    keys, text = plan()
    assert keys[:8] == ["greeting", "versicles", *rite.LESSONS]
    assert "One Lord, one Faith, one Baptism" in text["versicles"]
    assert "creed" not in keys and "intercessions" not in keys
    assert keys[8:19] == [
        "baptism_exhortation",
        "baptism_presentation",
        "profession",
        "candidate_litany",
        "candidate_prayer",
        "water",
        "baptism",
        "signing",
        "welcome",
        "peace",
        "offertory",
    ]
    assert keys[-4:] == ["communion", "post_communion", "blessing", "dismissal"]
    assert text["profession"].count("Do you believe and trust") == 3
    assert "consecrated by the Bishop" in text["signing"]
    assert "made regenerate" in text["water"]


def test_candidate_groups_and_ministries():
    for candidates, leader, communion in product(
        ("both", "children", "adults"), ("deacon", "bishop", "priest"), ("yes", "no")
    ):
        keys, text = plan(candidates=candidates, leader=leader, communion=communion)
        assert ("Have you already" in text["baptism_presentation"]) == (
            candidates != "children"
        )
        assert ("on behalf of this child" in text["baptism_presentation"]) == (
            candidates != "adults"
        )
        assert ("these children" in text["candidate_litany"]) == (
            candidates != "adults"
        )
        assert text["baptism_presentation"].count("I present N.N.") == (
            2 if candidates == "both" else 1
        )
        if leader == "deacon":
            assert not {"water", "candidate_prayer", "offertory", "blessing"} & set(
                keys
            )
            assert "Chrism" not in "".join(text.values())
            assert keys[-3:] == ["peace", "prayer", "verse"]
        elif communion == "no":
            assert keys[-3:] == ["peace", "prayer", "blessing"]
            assert "offertory" not in keys
        else:
            assert "offertory" in keys


def test_optional_opening_movement_and_gifts():
    keys, text = plan(
        greeting="seasonal",
        opening="confession",
        font="procession",
        gifts="both",
        signing="short",
        water="born",
    )
    assert keys[:9] == [
        "acclamation",
        "versicles",
        "purity",
        "law",
        "confession",
        "kyrie",
        "trisagion",
        "gloria",
        "collect",
    ]
    start = keys.index("font")
    assert keys[start : start + 7] == [
        "font",
        "water",
        "baptism",
        "signing",
        "garment",
        "candle",
        "welcome",
    ]
    assert "Psalm 42" in text["font"]
    assert "procession" not in text["water"]
    assert "born again by the Holy Spirit" in text["water"]
    assert "you are sealed" in text["signing"]
    assert "Paschal Candle" in text["candle"]
    assert "white garment" in text["garment"]
    keys, text = plan(leader="deacon", opening="confession", font="move")
    assert "confession" not in keys
    assert keys.index("font") + 1 == keys.index("baptism")


def test_settings():
    assert [key for _, keys in rite.GROUPS for key in keys] == list(rite.OPTIONS)
    assert rite.visible({}) == set(rite.OPTIONS) - {"special.baptism_prayer"}
    assert "special.baptism_prayer" in rite.visible(
        {"special.baptism_leader": "deacon"}
    )
    assert (
        "Our Father in heaven"
        in plan(leader="deacon", prayer="contemporary")[1]["prayer"]
    )
    assert "special.baptism_water" not in rite.visible(
        {"special.baptism_leader": "deacon"}
    )
    for key in rite.OPTIONS:
        with pytest.raises(ValueError):
            rite.sequence({key: []})
