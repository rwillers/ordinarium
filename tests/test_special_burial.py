"""The Burial Office and its joins, BCP fifth printing, pp. 247–266."""

import pytest

from ordinarium import special_burial as burial
from ordinarium.pastoral import render


def _options(**settings):
    return {
        "special.rite": "burial",
        **{"special.burial_" + k: v for k, v in settings.items()},
    }


def _order(**settings):
    parts = burial.sequence(_options(**settings))
    keys = [p if isinstance(p, str) else p[0] for p in parts]
    assert len(keys) == len(set(keys))
    return keys


def test_default_order_and_reception():
    assert _order(reception="yes") == [
        "reception",
        "procession",
        "collect",
        "first_lesson",
        "psalm",
        "second_lesson",
        "reading",
        "sermon",
        "creed",
        "lords_prayer",
        "intercessions",
        "commendation",
        "blessing",
        "dismissal",
        "committal",
        "committal_prayer",
        "committal_blessing",
        "committal_dismissal",
    ]
    assert _order(plan="reception") == ["reception"]
    assert _order(plan="office")[-1] == "dismissal"
    assert _order(plan="committal")[0] == "committal"
    assert not any(burial.appointments(_options(plan="committal")).values())
    assert "meet" in str(burial.sequence(_options(plan="reception")))


def test_prior_interment_and_absent_body():
    before = _order(plan="before", reception="yes", departure="hymn")
    assert before[0] == "committal" and before[-1] == "dismissal"
    for order in (before, _order(body="no", reception="yes", departure="hymn")):
        assert {"commendation", "reception", "departure"}.isdisjoint(order)
    assert "special.burial_body" not in burial.visible(_options(plan="before"))


def test_child_appointments_and_explicit_exceptions():
    opts = _options(age="child")
    assert burial.appointments(opts) == {
        "lesson_1": "Lamentations 3:22–26, 31–33",
        "lesson_2": "1 John 3:1–2",
        "psalm": "Psalm 23",
        "gospel": "John 6:37–40",
    }
    assert "took children into his arms" in str(burial.sequence(opts))
    assert _order(age="child")[2:6] == [
        "first_lesson",
        "second_lesson",
        "psalm",
        "reading",
    ]
    assert _order(age="child", psalm="Psalm 39")[2:7] == [
        "first_lesson",
        "psalm",
        "second_lesson",
        "second_psalm",
        "reading",
    ]
    assert _order(lesson_1="omit", lesson_2="omit")[2:4] == ["reading", "sermon"]


def test_communion_includes_burial_prayers_and_gospel():
    opts = _options(communion="yes")
    assert burial.uses_communion(opts)
    rows = _order(communion="yes")
    assert rows[rows.index("gospel") : rows.index("sursum_corda")] == [
        "gospel",
        "sermon",
        "creed",
        "intercessions",
        "peace",
        "offertory",
    ]
    assert rows.index("lords_prayer") > rows.index("consecration")
    assert rows[rows.index("communion") : rows.index("blessing")] == [
        "communion",
        "post_communion",
        "commendation",
    ]
    text = str(burial.sequence(opts))
    assert text.count("Hear our prayer.**") == 8
    assert "a foretaste of your heavenly banquet" in text


@pytest.mark.parametrize("leader", ["deacon", "lay"])
def test_non_priest_leadership(leader):
    assert {"blessing", "committal_blessing", "grave"}.isdisjoint(
        _order(leader=leader, grave="yes")
    )
    assert "special.burial_communion" not in burial.visible(_options(leader=leader))
    with pytest.raises(ValueError, match="priest or bishop"):
        _order(leader=leader, communion="yes")


@pytest.mark.parametrize(
    "settings",
    [
        {"lesson_1": "omit", "lesson_2": "omit", "gospel": "omit"},
        {"communion": "yes", "gospel": "omit"},
        {"age": []},
        {"plan": "other"},
        {"gospel": "Luke 1:1"},
    ],
)
def test_reject_invalid_combinations(settings):
    with pytest.raises(ValueError):
        _order(**settings)


def test_delayed_committal_and_cremation():
    opts = _options(
        plan="delayed",
        delayed_lesson="1 John 3:1–2",
        place="fire",
        form="alternative",
        grave="yes",
        lords_prayer="contemporary",
    )
    rows = burial.sequence(opts)
    assert [row[0] for row in rows][:3] == ["delayed_lesson", "homily", "committal"]
    assert "1 John 3:1–2" in rows[0][2]
    assert "to be consumed by fire" in rows[2][2]
    assert "earth is cast" not in str(rows)
    assert "Our Father in heaven" in str(rows)
    assert "this beloved child" in str(
        burial.sequence(_options(age="child", form="alternative"))
    )
    assert "to the deep" in str(burial.sequence(_options(place="deep")))
    assert "special.burial_grave" not in burial.visible(opts)


def test_pronouns_and_name_placeholders():
    opts = _options(
        wording="sister", reception="yes", grave="yes", prayer="veteran", rest="yes"
    )
    opts["special.person_deceased"] = "Private Name"
    parts = burial.sequence(opts)
    text = str(list(render("burial", opts, parts)))
    assert "Private Name" not in text
    assert "our sister N." in text and "N.." not in text
    assert "that he will raise her" in text and "that she may rest" in text
    assert "commit her body" in text and "make his face to shine upon her" in text
    assert "giving of her life" in text and "may her soul" in text
    assert "{" not in text.replace("{{ gospel_reference }}", "")


def test_every_option_and_group():
    grouped = [key for _, keys in burial.GROUPS for key in keys]
    assert grouped == list(burial.OPTIONS)
    for key, (_, values) in burial.OPTIONS.items():
        for value in values:
            opts = {key: value}
            rows = list(render("burial", opts, burial.sequence(opts)))
            assert "{" not in str(rows).replace("{{ gospel_reference }}", ""), (
                key,
                value,
            )


def test_prescribed_petitions_survive_eucharist_defaults(
    app, auth_client, service_factory
):
    from ordinarium.editions import resolve_edition
    from ordinarium.special import AST

    _, owner = auth_client
    service_factory(
        owner,
        398,
        rite=AST,
        service_date="2027-05-09",
        season="Easter",
        service_option_values={
            "special.rite": "burial",
            "prayers.form": "rat",
            "prayers.ast.delivery": "straight_through",
        },
    )
    with app.app_context():
        rows = resolve_edition(398, owner, "share")["context"]["ordinaries"]
        prayers = next(
            row for row in rows if row["token"] == "special:burial:intercessions"
        )
        assert prayers["text"].count("**Hear our prayer.**") == 8
        assert "Grant us grace to entrust" in prayers["text"]
