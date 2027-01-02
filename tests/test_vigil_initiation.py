"""2019 BCP fifth printing, pp. 162–172, 183–196 and 594–595."""

from itertools import product

import pytest

from ordinarium.vigil_initiation import OPTIONS, sequence
from ordinarium.special_vigil import sequence as vigil


def plan(rite="renewal", leader="priest", **fields):
    options = {"special.vigil_leader": leader, "special.initiation": rite}
    options.update({"special." + k: v for k, v in fields.items()})
    rows = sequence(options)
    text = {k: body for k, title, body in rows}
    assert len(rows) == len(text)
    assert all(title and body and "{leader}" not in body for k, title, body in rows)
    all_text = " ".join(text.values())
    assert all_text.count("I renounce them.") == 3
    assert all_text.count("Do you believe and trust in") == 3
    assert all_text.count("and the life everlasting. Amen.") == 1
    return text


@pytest.mark.parametrize("leader", ["priest", "bishop", "deacon", "authorized", "lay"])
def test_renewal_without_candidates(leader):
    text = plan(leader=leader)
    assert list(text) == ["renewal", "renewal_vows", "renewal_prayer"]
    assert "Through the Paschal mystery" in text["renewal"]
    assert "solemn promises and vows made at your Baptism" in text["renewal_vows"]
    assert "chief cornerstone" in text["renewal_prayer"]
    if leader not in ("bishop", "priest"):
        assert "Celebrant" not in " ".join(text.values())


def test_baptism_from_exhortation_to_welcome():
    text = plan("baptism", candidates="both")
    assert list(text) == [
        "baptism_exhortation",
        "baptism_presentation",
        "profession",
        "candidate_litany",
        "candidate_prayer",
        "water",
        "baptism",
        "signing",
        "welcome",
    ]
    assert "Dearly beloved" in text["baptism_exhortation"]
    assert text["baptism_presentation"].count("I present N.N.") == 2
    assert text["candidate_litany"].count("We beseech you") == 7
    assert "sanctify this water" in text["water"]
    assert (
        "in the Name of the Father, and of the Son, and of the Holy Spirit."
        in text["baptism"]
    )
    assert "receive the sign" in text["signing"]
    assert "fellowship of the Church" in text["welcome"]
    adult = plan("baptism")
    assert "on behalf of this child" not in adult["baptism_presentation"]
    assert "these children" not in adult["candidate_litany"]


def test_authorized_deacon_omissions_page_171():
    text = plan("baptism", "authorized", candidates="children", signing="short")
    assert "water" not in text and "candidate_prayer" not in text
    assert "Chrism" not in " ".join(text.values())
    assert "on behalf of this child" in text["baptism_presentation"]
    assert "Have you already been baptized" not in text["baptism_presentation"]
    assert "you are sealed" in text["signing"]


def test_combined_and_confirmation_only_page_594():
    text = plan(
        "combined",
        "bishop",
        reception="yes",
        reaffirmation="yes",
        confirmation="strengthen",
    )
    assert list(text) == [
        "baptism_presentation",
        "hands_presentation",
        "profession",
        "candidate_prayer",
        "water",
        "baptism",
        "signing",
        "welcome",
        "hands_prayer",
        "confirmation",
        "reception",
        "reaffirmation",
        "hands_chrism",
        "hands_conclusion",
    ]
    assert "Strengthen, O Lord" in text["confirmation"]
    assert "Almighty God deliver you" in text["profession"]
    text = plan("confirmation", "bishop")
    assert list(text) == [
        "hands_presentation",
        "profession",
        "hands_prayer",
        "confirmation",
        "hands_chrism",
        "hands_conclusion",
    ]
    assert "Almighty God deliver you" not in text["profession"]
    assert "Defend, O Lord" in text["confirmation"]
    assert "let your fatherly hand" in text["hands_conclusion"]
    reception = plan("confirmation", "bishop", confirmation="none", reception="yes")
    assert "confirmation" not in reception and "reception" in reception
    with pytest.raises(ValueError):
        plan("confirmation", "bishop", confirmation="none")


def test_only_authorized_choices_at_either_position():
    for leader, rite, position in product(
        ["priest", "bishop", "lay", "deacon", "authorized"],
        ["renewal", "baptism", "combined", "confirmation"],
        ["lessons", "sermon"],
    ):
        options = {
            "special.vigil_leader": leader,
            "special.initiation": rite,
            "special.initiation_position": position,
        }
        if leader != "bishop" and (
            rite in ("combined", "confirmation")
            or (rite == "baptism" and leader in ("lay", "deacon"))
        ):
            with pytest.raises(ValueError):
                vigil(options)
            continue
        section = list(plan(rite, leader))
        keys = [item if isinstance(item, str) else item[0] for item in vigil(options)]
        assert len(keys) == len(set(keys))
        index = keys.index(section[0])
        assert keys[index : index + len(section)] == section
        if position == "lessons":
            assert keys[index + len(section)] == "easter_acclamation"
        else:
            assert keys[index - 1] == "sermon"
            assert keys[index + len(section)] == "intercessions"


@pytest.mark.parametrize("key", OPTIONS)
def test_invalid_initiation_setting(key):
    with pytest.raises(ValueError):
        sequence({key: "other"})
