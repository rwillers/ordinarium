"""Good Friday, pp. 565–577."""

from itertools import product

import pytest

from ordinarium.special_friday import sequence


def _plan(options):
    items = sequence(options)
    keys = [part if isinstance(part, str) else part[0] for part in items]
    text = {part[0]: part[2] for part in items if isinstance(part, tuple)}
    return keys, text


def test_friday_collects_and_reproaches():
    keys, text = _plan({})
    assert keys == [
        "entrance",
        "friday_collect",
        "first_lesson",
        "psalm",
        "second_lesson",
        "passion",
        "sermon",
        "solemn_collects",
        "cross",
        "reproaches",
        "friday_prayer",
        "conclusion",
    ]
    assert "enter in silence" in text["entrance"]
    assert text["solemn_collects"].count("*Silence*") == 10
    assert text["solemn_collects"].count("**Amen.**") == 10
    assert "the holy Church throughout the world" in text["solemn_collects"]
    assert "O God of unchangeable power" in text["solemn_collects"]
    assert text["reproaches"].startswith("O my people,")
    assert text["reproaches"].count("Holy Immortal One") == 6
    assert "O my church" in text["reproaches"]


def test_friday_departure_and_distribution_for_every_devotion_choice():
    names = ["cross", "reproaches", "anthem_one", "anthem_two", "reserved"]
    for settings in product(["yes", "no"], repeat=len(names)):
        options = dict(zip(names, settings))
        keys, text = _plan({"special." + k: v for k, v in options.items()})
        for name in names[:-1]:
            assert (name in keys) == (options[name] == "yes")
        assert not set(keys).intersection(
            {"blessing", "dismissal", "offertory", "consecration", "gospel"}
        )
        assert keys.count("friday_prayer") == 1
        assert "deliver us from evil. Amen." in text["friday_prayer"]
        assert "kingdom," not in text["friday_prayer"]
        assert text["conclusion"].endswith(
            "*The Ministers and People depart in silence.*"
        )
        if options["reserved"] == "yes":
            assert keys[-5:] == [
                "friday_confession",
                "friday_absolution",
                "friday_prayer",
                "distribution",
                "conclusion",
            ]
            assert "The Bishop or Priest" in text["friday_absolution"]
        else:
            assert keys[-2:] == ["friday_prayer", "conclusion"]
            assert "distribution" not in text


@pytest.mark.parametrize("leader", ["lay", "deacon"])
def test_friday_no_reserved_communion_without_priest(leader):
    options = {"special.friday_leader": leader, "lords_prayer.form": "contemporary"}
    keys, text = _plan(options)
    assert "friday_absolution" not in keys
    assert "Our Father in heaven" in text["friday_prayer"]
    with pytest.raises(ValueError, match="absolution"):
        sequence({**options, "special.reserved": "yes"})


@pytest.mark.parametrize(
    "field", ["reserved", "friday_leader", "passion", "cross", "narrator"]
)
def test_reject_invalid_options(field):
    with pytest.raises(ValueError):
        sequence({"special." + field: "<unknown>"})
