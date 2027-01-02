"""BCP pp. 175–196. Protect the three distinct entrances and exits."""

from itertools import product

import pytest

from ordinarium import special_confirmation as rite
from ordinarium.placements import RITES
from ordinarium.special import AST


def plan(**fields):
    options = {"special.confirmation_" + key: value for key, value in fields.items()}
    rows = rite.sequence(options)
    keys = [row if isinstance(row, str) else row[0] for row in rows]
    assert len(keys) == len(set(keys))
    assert all(row in RITES[AST].roles.values() for row in rows if isinstance(row, str))
    text = {row[0]: row[2] for row in rows if isinstance(row, tuple)}
    assert all("{leader}" not in body for body in text.values())
    return keys, text


def test_confirmation_follows_creed():
    keys, text = plan()
    start = keys.index("sermon")
    assert keys[start : start + 7] == [
        "sermon",
        "creed",
        "hands_presentation",
        "exhortation",
        "examination",
        "hands_prayer",
        "confirmation",
    ]
    assert text["examination"].count("I renounce them.") == 3
    assert "Do you believe and trust" not in text["examination"]
    assert "receive the laying on of hands" in text["hands_presentation"]
    assert "Let us pray." in text["hands_prayer"]
    assert "intercessions" not in keys
    assert keys.index("peace") + 1 == keys.index("offertory")
    assert keys[-3:] == ["post_communion", "confirmation_blessing", "dismissal"]
    keys, _ = plan(communion="no", blessing="usual", intercessions="yes")
    assert keys[-4:] == ["invitation", "peace", "prayer", "blessing"]


def test_combined_follows_sermon():
    keys, text = plan(
        order="combined",
        candidates="both",
        communion="no",
        gifts="both",
        font="procession",
    )
    assert not {"creed", "exhortation", "candidate_litany", "intercessions"} & set(keys)
    start = keys.index("sermon")
    assert keys[start : start + 13] == [
        "sermon",
        "baptism_presentation",
        "hands_presentation",
        "profession",
        "candidate_prayer",
        "font",
        "water",
        "baptism",
        "signing",
        "garment",
        "candle",
        "welcome",
        "hands_prayer",
    ]
    assert text["baptism_presentation"].count("I present N.N.") == 2
    assert "Bishop" in text["water"]
    assert text["profession"].count("Do you believe and trust") == 3
    assert keys.index("peace") + 1 == keys.index("offertory")


def test_groups_are_independent():
    for order, form, reception, reaffirmation in product(
        ("standalone", "combined"),
        ("none", "defend", "strengthen"),
        ("yes", "no"),
        ("yes", "no"),
    ):
        opts = dict(
            order=order, form=form, reception=reception, reaffirmation=reaffirmation
        )
        if form == "none" and reception == reaffirmation == "no":
            with pytest.raises(ValueError):
                plan(**opts)
            continue
        keys, text = plan(**opts)
        assert ("confirmation" in keys) == (form != "none")
        assert ("reception" in keys) == (reception == "yes")
        assert ("reaffirmation" in keys) == (reaffirmation == "yes")
        if form != "none":
            assert form.capitalize() + ", O Lord" in text["confirmation"]


def test_renewal_replaces_creed_and_rejoins_prayers():
    keys, text = plan(
        order="renewal", form="none", reception="yes", intercessions="yes"
    )
    start = keys.index("sermon")
    assert keys[start : start + 5] == [
        "sermon",
        "renewal",
        "renewal_vows",
        "renewal_prayer",
        "intercessions",
    ]
    assert "Lenten observance" not in text["renewal"]
    assert not {"hands_prayer", "creed", "reception", "invitation", "baptism"} & set(
        keys
    )
    assert "chief cornerstone" in text["renewal_prayer"]


def test_settings():
    assert [key for _, keys in rite.GROUPS for key in keys] == list(rite.OPTIONS)
    assert rite.visible({"special.confirmation_order": "renewal"}) == {
        "special.confirmation_order"
    }
    assert "special.confirmation_candidates" not in rite.visible({})
    assert "special.confirmation_prayer" in rite.visible(
        {"special.confirmation_communion": "no"}
    )
    assert (
        "Our Father in heaven"
        in plan(communion="no", prayer="contemporary")[1]["prayer"]
    )
    assert "special.confirmation_candidates" in rite.visible(
        {"special.confirmation_order": "combined"}
    )
    for key in rite.OPTIONS:
        with pytest.raises(ValueError):
            rite.sequence({key: []})
