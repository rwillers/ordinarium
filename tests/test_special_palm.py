"""Palm Sunday choices, BCP pp. 554–558."""

import pytest
from jinja2 import StrictUndefined, Template

from ordinarium.passion import appointments
from ordinarium.special_palm import PASSION, sequence


def _keys(options):
    return [part if isinstance(part, str) else part[0] for part in sequence(options)]


def test_join_at_salutation_and_collect():
    assert _keys({})[:13] == [
        "anthem",
        "introduction",
        "procession_gospel",
        "branches",
        "procession",
        "collect",
        "first_lesson",
        "psalm",
        "second_lesson",
        "passion",
        "sermon",
        "creed",
        "intercessions",
    ]
    parts = _keys({"special.creed": "no", "special.halt": "yes"})
    assert parts[5:7] == ["halt", "collect"]
    assert parts[parts.index("sermon") + 1] == "confession"
    assert "creed" not in parts and "intercessions" not in parts


def test_eucharist_alone_requires_creed_and_prayers():
    parts = _keys({"special.order": "eucharist", "special.creed": "no"})
    assert parts[:6] == [
        "acclamation",
        "purity",
        "law",
        "kyrie",
        "trisagion",
        "collect",
    ]
    assert "procession_gospel" not in parts and "procession" not in parts
    assert parts[parts.index("sermon") + 1 : parts.index("confession")] == [
        "creed",
        "intercessions",
    ]
    assert "gospel" not in parts and "passion" in parts


@pytest.mark.parametrize("leader", ["deacon", "lay"])
def test_palms_without_priest(leader):
    options = {"special.palm_leader": leader}
    with pytest.raises(ValueError, match="bishop or priest"):
        sequence(options)
    options.update(
        {"special.order": "palms", "special.procession": "no", "special.halt": "yes"}
    )
    assert _keys(options) == ["anthem", "introduction", "procession_gospel", "branches"]
    for _, _, text in sequence(options):
        assert "Celebrant" not in text and "Priest" not in text


@pytest.mark.parametrize(
    "day,entry,full,short,stand,kneel",
    [
        (
            "2026-03-29",
            "Matthew 21:1–11",
            "Matthew 26:36–27:66",
            "Matthew 27:1–54",
            "Matthew 27:33",
            "Matthew 27:50",
        ),
        (
            "2027-03-21",
            "Mark 11:1–11a",
            "Mark 14:32–15:47",
            "Mark 15:1–39",
            "Mark 15:22",
            "Mark 15:37",
        ),
        (
            "2028-04-09",
            "Luke 19:28–40",
            "Luke 22:39–23:56",
            "Luke 23:1–49",
            "Luke 23:33",
            "Luke 23:46",
        ),
    ],
)
def test_two_gospels(app, day, entry, full, short, stand, kneel):
    for length, passage in [("full", full), ("short", short)]:
        options = {
            "special.rite": "palm",
            "special.passion": length,
            "special.reader": "Anne O’Neill",
        }
        with app.app_context():
            refs, context = appointments(options, day)
        context.update({key + "_reference": value for key, value in refs.items()})

        def render(template):
            return Template(template, undefined=StrictUndefined).render(context)

        tri = render(sequence(options)[2][2])
        passion = render(PASSION[2])
        assert entry in tri and passage not in tri
        assert entry not in passion and passage in passion
        assert stand in passion and kneel in passion
        assert "Anne O’Neill" in passion and "Anne O’Neill" not in PASSION[2]
        for response in ("Glory to you", "Praise to you"):
            assert response in tri and response not in passion


@pytest.mark.parametrize(
    "name", ["{{name}}", "<b>Reader</b>", "A\nB", "A" * 81, "[name](link)"]
)
def test_role_names_are_plain_text(name):
    with pytest.raises(ValueError):
        sequence({"special.readers": "parts", "special.narrator": name})
