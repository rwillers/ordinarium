import pytest
from ordinarium import pastoral, special
from ordinarium.special_dates import configure
from ordinarium.service_copy import template_configuration


def test_private_roles(monkeypatch):
    class Rite:
        @staticmethod
        def visible(options):
            return set()

    monkeypatch.setattr(special, "module", lambda slug: Rite)
    options = {"special.rite": "burial", "special.person_deceased": "Zoë O’Neill"}
    parts = [("prayer", "Prayer", "Remember {{ pastoral_deceased }}.")]
    assert list(pastoral.render("burial", options, parts))[0][2] == "Remember N."
    options[pastoral.DISPLAY] = "show"
    assert (
        list(pastoral.render("burial", options, parts))[0][2] == "Remember Zoë O’Neill."
    )
    source = dict(
        service={"rite": special.AST},
        service_option_values=options,
        order_tokens=[],
        disabled_tokens=[],
        custom_rows=[],
    )
    assert template_configuration(source)["service_option_values"] == {
        "special.rite": "burial"
    }
    for name in ("**bold**", "<i>", "\n", "1", "X" * 81, "{{x}}"):
        with pytest.raises(ValueError):
            pastoral.validate_names({"special.person_deceased": name})


def test_any_date(monkeypatch):
    monkeypatch.setitem(pastoral.TITLES, "burial", "Burial of the Dead")
    for day in ("2027-03-01", "2027-04-11", None):
        payload = dict(rite=special.AST, service_date=day)
        configure(payload, "burial")
        assert payload["title"] == "Burial of the Dead"
        assert "burial" not in special.choices(day)
