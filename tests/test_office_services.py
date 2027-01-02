from datetime import date
import pytest

from ordinarium.offices import DAILY, MORNING, EVENING, readings
from ordinarium.service_review import check_service
from ordinarium.editions import resolve_edition
from ordinarium.service_copy import template_configuration, load_service_copy_source
from ordinarium.db import get_database_gateway
from ordinarium.office_plan import groups
from ordinarium.service_option_registry import get_service_option_definitions_for_rite


@pytest.mark.parametrize("rite", DAILY)
def test_plan_and_publish_offices(app, auth_client, rite):
    client, owner = auth_client
    response = client.post(
        "/services/new", data=dict(rite=rite, service_date="2027-01-05")
    )
    assert response.status_code == 302
    path = response.location
    sid = int(path.split("/")[-1])
    page = client.get(path)
    assert page.status_code == 200
    assert "Office settings" in page.text and ">Penitential Order<" not in page.text
    assert client.get(path + "/edit-liturgy").status_code == 200
    assert client.get(path + "/documents").status_code == 200
    view = client.get(path + "/view")
    assert "New Coverdale Psalter" in view.text and "The Offertory" not in view.text
    with app.app_context():
        definitions = get_service_option_definitions_for_rite(rite)
        assert {k for _, keys in groups(definitions) for k in keys} == set(definitions)
        review = check_service(sid, owner, "share")
        assert not review["pending"], review["pending"]
        for audience in ("celebrant", "reader", "bulletin", "musician", "order"):
            edition = resolve_edition(sid, owner, "offline", audience=audience)
            assert edition["context"]["ordinaries"]

    def change(**options):
        return client.post(
            path + "/service-options",
            json={"option_values": {"office." + k: v for k, v in options.items()}},
        )

    assert change(psalm_selection="999").status_code == 400
    assert change(first="<script>1").status_code == 400
    assert (
        change(
            officiant="priest",
            lessons="two-year",
            psalm_selection="23:1",
            sermon="lessons",
        ).status_code
        == 200
    )
    view = client.get(path + "/view")
    assert "therefore I can lack nothing" in view.text
    with app.app_context():
        edition = resolve_edition(sid, owner, "offline")
        roles = [r.get("office_role") for r in edition["context"]["ordinaries"]]
        assert (
            "lesson_2" not in roles
            and roles.index("sermon") == roles.index("canticle_1") + 1
        )
        settings = template_configuration(
            load_service_copy_source(get_database_gateway(), sid, owner)
        )["service_option_values"]
        assert (
            "office.psalm_selection" not in settings
            and settings["office.lessons"] == "two-year"
        )
    assert client.patch(path, data={"service_date": "2027-03-29", "autosave": 1}).json[
        "ok"
    ]
    assert "therefore I can lack nothing" in client.get(path + "/view").text


def test_multiple_offices_share_a_date(auth_client):
    client, _ = auth_client
    for rite in DAILY:
        response = client.post(
            "/services/review-dates", data=dict(rite=rite, service_date="2027-01-05")
        )
        assert "1 to create" in response.text
        assert (
            client.post(
                "/services/new", data=dict(rite=rite, service_date="2027-01-05")
            ).status_code
            == 302
        )


def test_principal_feast_collect_and_easter_vi(app):
    from ordinarium.office_rendering import collect
    from ordinarium.psalter import portions

    with app.app_context():
        for day in (date(2027, 1, 7), date(2027, 5, 7)):
            assert collect(day, None) == collect(day.replace(day=day.day - 1), None)
        assert readings(
            MORNING, date(2027, 1, 5), {"office.holy_day": "yes"}
        ) == readings(MORNING, date(2027, 1, 5), {})
        refs = readings(MORNING, date(2027, 5, 2), {"office.principal": "yes"})
        assert portions(refs["psalm"])["33"][-1] == 21


def test_insert_custom_on_implicit_office(auth_client, service_factory, app):
    client, owner = auth_client
    service_factory(owner, 311, rite=MORNING, service_date="2027-03-29")
    assert client.post(
        "/service/311/custom-element",
        data=dict(
            title="Local intercessions",
            text="For the parish",
            insert_after="text:710003",
            autosave=1,
        ),
    ).json["ok"]
    with app.app_context():
        rows = resolve_edition(311, owner, "share")["context"]["ordinaries"]
        idx = next(i for i, r in enumerate(rows) if r["token"] == "text:710003")
        assert rows[idx + 1]["title"] == "Local intercessions"
        day = date(2027, 3, 29)
        assert readings(MORNING, day, {"office.holy_day": "yes"}) == readings(
            MORNING, day, {}
        )


def test_split_cycle_restores_position_after_reorder(app, auth_client, service_factory):
    from ordinarium.office_plan import ROLES
    from ordinarium.team_services import occurrences

    client, owner = auth_client
    service_factory(
        owner,
        300,
        service_date="2027-03-09",
        rite=MORNING,
        service_option_values={"office.lessons": "two-year"},
    )

    def roles():
        saved = get_database_gateway().fetch_one("select * from services where id=300")
        return [r["token"] for r in occurrences(saved)]

    with app.app_context():
        first = roles()
        assert "text:710006" not in first and "text:710019" not in first
    assert (
        client.patch(
            "/service/300", data=dict(ids=",".join(first), disabled="", autosave=1)
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/service/300/service-options",
            json={"option_values": {"office.lessons": None}},
        ).status_code
        == 200
    )
    with app.app_context():
        second = roles()
        assert [ROLES[MORNING][k] for k in second][4:9] == [
            "lesson_1",
            "canticle_1",
            "lesson_2",
            "canticle_2",
            "creed",
        ]


def test_office_errors_do_not_disclose_exception_details(
    auth_client, service_factory, monkeypatch
):
    client, owner = auth_client
    service_factory(owner, 312, rite=MORNING, service_date="2027-01-05")

    def unavailable(*args):
        raise ValueError("private diagnostic")

    monkeypatch.setattr("ordinarium.offices.readings", unavailable)
    path = "/service/312"
    patch = {
        "option_values": {"office.psalm_selection": "23"},
        "row_token": "text:710003",
    }
    for response in (
        client.patch(path, data={"service_date": "2027-01-06", "autosave": 1}),
        client.post(path + "/service-options", json=patch),
        client.post(path + "/service-option-preview", json=patch),
    ):
        assert response.status_code == 400
        assert "private diagnostic" not in response.text
        assert "Check the" in response.json["error"]
