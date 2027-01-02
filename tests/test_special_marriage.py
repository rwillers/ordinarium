"""Matrimony, the banns, and the Declaration of Intention (BCP pp. 199–214)."""

import pytest

from ordinarium import pastoral, special
from ordinarium.special_marriage import (
    GROUPS,
    OPTIONS,
    adapt,
    appointments,
    sequence,
    uses_communion,
    visible,
)


def _options(**settings):
    return {"special.marriage_" + k: v for k, v in settings.items()}


def _parts(**settings):
    options = _options(**settings)
    rows = sequence(options)
    keys = [row if isinstance(row, str) else row[0] for row in rows]
    assert len(keys) == len(set(keys))
    return keys, {row[0]: row[2] for row in rows if isinstance(row, tuple)}


def test_order_without_communion():
    keys, text = _parts(presentation="both", register="public")
    assert keys == [
        "entrance",
        "address",
        "consent",
        "presentation",
        "marriage_collect",
        "first_lesson",
        "psalm",
        "second_lesson",
        "reading",
        "sermon",
        "vows",
        "ring_blessing",
        "rings",
        "pronouncement",
        "register",
        "marriage_prayer",
        "prayers",
        "marriage_blessing",
        "nuptial",
        "marriage_peace",
        "departure",
    ]
    assert text["consent"].count("I will.") == 2
    assert "We will." in text["consent"] and "We do." in text["presentation"]
    assert text["vows"].count("This is my solemn vow.") == 2
    assert text["prayers"].count("Lord, in your mercy:") == 8
    assert text["rings"].count("I give you this ring") == 2
    assert "giving and receiving of a ring" in text["pronouncement"]
    assert "God the Father, God the Son, God the Holy Spirit" in text["nuptial"]
    assert "register" not in text["departure"]


def test_1662_forms_are_independent_and_do_not_change_the_vows():
    _, ordinary = _parts()
    _, exam = _parts(examination="1662")
    _, ring = _parts(ring_words="1662", rings="bride")
    assert "Will you obey him and serve him" in exam["consent"]
    assert ordinary["rings"] == exam["rings"]
    assert "Will you obey him and serve him" not in ring["consent"]
    assert ring["rings"].count("With this ring I marry you") == 1
    assert ordinary["vows"] == exam["vows"] == ring["vows"]


def test_deacon_officiates_without_episcopal_or_priestly_blessings():
    keys, text = _parts(leader="deacon", bless_rings="yes", prayer="contemporary")
    assert "rings" in keys and "marriage_blessing" in keys
    assert "Our Father in heaven" in text["marriage_prayer"]
    assert not {"ring_blessing", "nuptial", "communion", "blessing"} & set(keys)
    fields = visible(_options(leader="deacon"))
    assert "special.marriage_bless_rings" not in fields
    assert "special.marriage_communion" not in fields
    with pytest.raises(ValueError, match="priest or bishop"):
        _parts(leader="deacon", communion="yes")


def test_no_rings_no_pronouncement_clause():
    keys, text = _parts(rings="none", introduction="yes", peace="no")
    assert not {"marriage_peace", "rings", "ring_blessing"} & set(keys)
    assert "ring" not in text["pronouncement"]
    assert "joining of hands," in text["pronouncement"]
    assert keys[-2:] == ["introduction", "departure"]
    assert "immediately after the rite" in text["departure"]


def test_communion_and_optional_second_lords_prayer():
    keys, text = _parts(communion="yes")
    assert keys[keys.index("sermon") - 1] == "gospel"
    assert keys[keys.index("marriage_peace") + 1] == "offertory"
    assert "marriage_prayer" not in keys and "lords_prayer" in keys
    assert keys[-5:] == [
        "communion",
        "marriage_post",
        "blessing",
        "dismissal",
        "departure",
    ]
    assert "O God, the giver of all" in text["marriage_post"]
    assert "present the offerings" in adapt("offertory", "Stock", {})
    assert "after the Ministers" in adapt("communion", "Stock", {})
    assert adapt("sermon", "Stock", {}) == "Stock"
    keys, _ = _parts(communion="yes", repeat="yes")
    assert (
        keys.index("marriage_prayer") + 1
        == keys.index("prayers")
        < keys.index("lords_prayer")
    )


def test_readings_and_psalm_position():
    keys, _ = _parts(lesson_1="none", communion="yes")
    assert keys[keys.index("sermon") - 3 : keys.index("sermon")] == [
        "second_lesson",
        "psalm",
        "gospel",
    ]
    options = _options(lesson_1="none", lesson_2="none", gospel="light")
    assert "special.marriage_psalm" not in visible(options)
    assert appointments(options) == {
        "lesson_1": "",
        "lesson_2": "",
        "psalm": "",
        "gospel": "Matthew 5:13–16",
    }
    assert appointments(_options(lesson_1="tobit"))["lesson_1"] == "Tobit 8:5b–8"
    with pytest.raises(ValueError, match="Gospel"):
        _parts(communion="yes", gospel="none")
    with pytest.raises(ValueError, match="at least one"):
        _parts(lesson_1="none", lesson_2="none", gospel="none")
    with pytest.raises(ValueError, match="Gospel"):
        _parts(gospel="invented")


@pytest.mark.parametrize("mode", ["banns", "declaration", "signing"])
def test_preparatory_forms_are_separate(mode):
    opts = _options(service=mode, communion="yes")
    assert not uses_communion(opts)
    assert not any(appointments(opts).values())
    assert "special.marriage_leader" not in visible(opts)
    keys, text = _parts(service=mode, asking="second", families="no")
    if mode == "banns":
        assert keys == ["banns"] and "second time of asking" in text["banns"]
    elif mode == "declaration":
        assert keys == ["declaration"] and "sign and date" in text["declaration"]
    else:
        assert keys == [
            "address_intention",
            "declaration",
            "signing",
            "intention_prayer",
        ]
        assert "After the Peace" in text["address_intention"]
        assert "Is this your intention?" in text["signing"]
        assert "families" not in text["intention_prayer"]
        _, included = _parts(service=mode)
        assert included["intention_prayer"].count("families") == 2


def test_names_use_shared_opt_in_and_keep_speaker_order(monkeypatch):
    opts = {"special.person_groom": "Richard", "special.person_bride": "Mary"}

    def render():
        return {
            p[0]: p[2]
            for p in pastoral.render("marriage", opts, sequence(opts))
            if isinstance(p, tuple)
        }

    private = render()
    assert "I, N., take you, N.," in private["vows"]
    assert "Mary" not in str(private)
    # Use the shared name renderer with this module independently of picker activation.
    opts["special.include_names"] = "show"
    monkeypatch.setitem(special.TITLES, "marriage", "Holy Matrimony")
    shared = render()
    assert "I, Richard, take you, Mary, to be my wife" in shared["vows"]
    assert "I, Mary, take you, Richard, to be my husband" in shared["vows"]
    assert "Mary, I give you this ring" in shared["rings"]
    assert "Richard, I give you this ring" in shared["rings"]


def test_fields_are_grouped_once_and_defaults_match():
    keys = [key for _, group in GROUPS for key in group]
    assert len(keys) == len(set(keys)) == len(OPTIONS)
    assert set(keys) == set(OPTIONS)
    assert sequence(
        {key: next(iter(choices)) for key, (_, choices) in OPTIONS.items()}
    ) == sequence({})
