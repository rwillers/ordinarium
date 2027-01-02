"""Sequence and prayer book safeguards, fifth printing pp. 543–552."""

from itertools import product

import pytest

from ordinarium.placements import RITES
from ordinarium.special_ash import OPTIONS, sequence, validate


def _keys(parts):
    return [part if isinstance(part, str) else part[0] for part in parts]


def _texts(parts):
    return {part[0]: part[2] for part in parts if isinstance(part, tuple)}


def test_ash_page_543_to_551_sequence():
    parts = sequence({})
    assert _keys(parts) == [
        "opening",
        "invitation",
        "ash_collect",
        "first_lesson",
        "psalm",
        "second_lesson",
        "gospel",
        "sermon",
        "penitence",
        "ashes",
        "penitential_psalm",
        "litany",
        "absolution",
        "comfortable_words",
        "ash_peace",
        "offertory",
        "sursum_corda",
        "sanctus",
        "consecration",
        "lords_prayer",
        "fraction",
        "humble_access",
        "agnus_dei",
        "communion",
        "post_communion",
        "conclusion",
        "blessing",
        "dismissal",
    ]
    text = _texts(parts)
    assert "Remember that you are dust" in text["ashes"]
    psalm = text["penitential_psalm"]
    assert "**1** Have mercy upon me" in psalm
    assert "**17** The sacrifice of God" in psalm
    assert "**18**" not in psalm and "Glory be" not in psalm
    assert text["litany"].count("**For we have sinned against you.**") == 13
    assert "Show favor to your people" in text["litany"]
    assert "He pardons and absolves" in text["absolution"]


def test_authorized_leader_uses_prayer_and_simple_gospel():
    parts = sequence(
        {
            "special.communion": "no",
            "special.leader": "authorized",
            "special.absolution": "second",
            "special.invitation": "sermon",
            "special.ashes": "no",
            "special.comfort": "no",
            "lords_prayer.form": "contemporary",
        }
    )
    assert _keys(parts) == [
        "opening",
        "ash_collect",
        "first_lesson",
        "psalm",
        "second_lesson",
        "reading",
        "sermon",
        "invitation",
        "penitence",
        "penitential_psalm",
        "litany",
        "pardon",
        "ash_peace",
        "ash_prayer",
        "conclusion",
    ]
    text = _texts(parts)
    assert "Grant to your faithful people, merciful Lord" in text["pardon"]
    assert "Our Father in heaven" in text["ash_prayer"]
    assert "gospel_reference" in text["reading"]
    assert "Glory to you" not in text["reading"]
    assert "Priest" not in " ".join(text.values())


@pytest.mark.parametrize("extra", [{}, {"special.communion": "yes"}])
def test_no_eucharist_for_deacon_or_lay_leader(extra):
    with pytest.raises(ValueError, match="bishop or priest"):
        sequence({"special.leader": "authorized", **extra})


@pytest.mark.parametrize("key", OPTIONS)
def test_reject_unrecognized_options(key):
    with pytest.raises(ValueError):
        validate({key: "unknown"})


def test_all_permitted_orders_preserve_invitation_silence_and_prayer():
    roles = RITES["Anglican Standard Text"].roles.values()
    for values in product(*(choices for _, choices in OPTIONS.values())):
        options = dict(zip(OPTIONS, values))
        eucharist = options["special.communion"] == "yes"
        if eucharist and options["special.leader"] == "authorized":
            continue
        parts = sequence(options)
        keys = _keys(parts)
        text = _texts(parts)
        assert all(p in roles for p in parts if isinstance(p, str))
        assert len(keys) == len(set(keys))
        assert "should not be omitted or reduced to a mere pause" in text["invitation"]
        assert keys.count("lords_prayer") + keys.count("ash_prayer") == 1
        assert ("consecration" in keys) == eucharist
        assert ("ashes" in keys) == (options["special.ashes"] == "yes")
        assert ("conclusion" in keys) == (options["special.conclusion"] == "yes")
        if (
            options["special.leader"] == "priest"
            and options["special.absolution"] == "second"
        ):
            assert "our heavenly Father" in text["absolution"]
