"""The Great Vigil, pp. 581–595."""

import pytest

from ordinarium.special_vigil import sequence, adapt
from ordinarium.vigil_initiation import sequence as initiation


def _keys(rows):
    return [part if isinstance(part, str) else part[0] for part in rows]


def _texts(rows):
    return {p[0]: p[2] for p in rows if isinstance(p, tuple)}


def test_vigil_marking_precedes_lighting():
    rows = sequence({"special.mark": "yes", "special.studs": "yes"})
    assert _keys(rows)[:6] == [
        "fire",
        "marking",
        "lighting",
        "procession",
        "exsultet",
        "lessons",
    ]
    text = _texts(rows)
    assert "fourth number" in text["marking"] and "incense studs" in text["marking"]
    assert "pausing three times" in text["procession"]
    assert "Rejoice now, heavenly hosts" in text["exsultet"]
    assert "May Christ, the Morning Star" in text["exsultet"]
    assert "O happy fault" in text["exsultet"]
    assert "The Lord is risen indeed!" in text["easter_acclamation"]
    assert "the great Shepherd" in text["vigil_blessing"]
    assert _keys(rows)[-2:] == ["vigil_blessing", "dismissal"]
    assert "marking" not in _keys(sequence({"special.studs": "yes"}))


@pytest.mark.parametrize("order", ["renewal", "baptism", "combined", "confirmation"])
@pytest.mark.parametrize("position", ["lessons", "sermon"])
def test_vigil_initiation_once(order, position):
    options = {
        "special.vigil_leader": "bishop",
        "special.initiation": order,
        "special.initiation_position": position,
    }
    keys = _keys(sequence(options))
    rite = _keys(initiation(options))
    assert len(keys) == len(set(keys))
    assert not {"creed", "first_lesson", "acclamation"}.intersection(keys)
    before, after = (
        ("lesson_9", "easter_acclamation")
        if position == "lessons"
        else ("sermon", "intercessions")
    )
    assert keys[keys.index(before) + 1 : keys.index(after)] == rite
    assert keys[keys.index("easter_acclamation") : keys.index("sermon") + 1] == [
        "easter_acclamation",
        "praise",
        "vigil_collect",
        "second_lesson",
        "vigil_psalm",
        "vigil_gospel",
        "sermon",
    ]


@pytest.mark.parametrize("leader", ["deacon", "lay", "authorized"])
def test_vigil_without_priest(leader):
    options = {"special.vigil_leader": leader}
    rows = sequence(options)
    keys = _keys(rows)
    assert keys[-3:] == ["intercessions", "vigil_prayer", "dismissal"]
    assert not {"consecration", "blessing", "vigil_blessing", "communion"}.intersection(
        keys
    )
    assert "Deacon or Priest" not in _texts(rows)["vigil_gospel"]
    assert "Priest" not in adapt(
        "dismissal", "The Deacon, or the Priest, may dismiss", options
    )
    assert "Celebrant" not in adapt("intercessions", "The Celebrant concludes", options)


def test_authorized_deacon():
    rows = sequence(
        {
            "special.vigil_leader": "authorized",
            "special.initiation": "baptism",
            "special.vigil_reserved": "yes",
        }
    )
    assert "baptism" in _keys(rows)
    assert _keys(rows)[-4:] == [
        "intercessions",
        "vigil_prayer",
        "reserved",
        "dismissal",
    ]
    assert "consecration" not in _keys(rows)
    for leader in ["priest", "bishop", "deacon", "lay"]:
        with pytest.raises(ValueError, match="authorization"):
            sequence({"special.vigil_leader": leader, "special.vigil_reserved": "yes"})


@pytest.mark.parametrize(
    ("song", "phrase"),
    [
        ("te_deum", "Te Deum"),
        ("pascha", "Pascha Nostrum"),
        ("gloria", "Glory to God"),
        ("other", "hymn of praise"),
    ],
)
def test_vigil_praise_and_alternatives(song, phrase):
    rows = sequence(
        {
            "special.praise": song,
            "special.vigil_blessing": "usual",
            "special.vigil_psalm": "none",
        }
    )
    assert phrase in _texts(rows)["praise"]
    assert "vigil_psalm" not in _keys(rows)
    assert _keys(rows)[-2:] == ["blessing", "dismissal"]


def test_vigil_zephaniah_collect_moves_with_its_lesson():
    rows = sequence({"special.lessons": "12,5,1", "special.alternate": "yes"})
    assert _keys(rows)[5:8] == ["lesson_12", "lesson_5", "lesson_1"]
    assert "O God of unchangeable power" in _texts(rows)["lesson_12"]
    assert "O God of unchangeable power" not in _texts(rows)["lesson_1"]
