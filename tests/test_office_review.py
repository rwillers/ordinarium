from datetime import date
import re

import pytest

from ordinarium import service_options
from ordinarium.offices import DAILY, EVENING, MORNING, OFFICES, readings

PATH = "/services/review-dates"


def test_incomplete_offices_are_unavailable(auth_client, monkeypatch):
    client, _ = auth_client
    monkeypatch.setattr(service_options, "ENABLED_OFFICES", ())
    for rite in OFFICES:
        response = client.post(PATH, data=dict(rite=rite, service_date="2027-01-05"))
        assert response.status_code == 400


@pytest.mark.parametrize("rite", DAILY)
def test_ordinary_weekday_needs_no_eucharistic_confirmation(
    auth_client, monkeypatch, rite
):
    client, _ = auth_client
    monkeypatch.setattr(service_options, "ENABLED_OFFICES", DAILY)
    data = dict(rite=rite, service_date="2027-01-05")
    review = client.post(PATH, data=data)
    assert review.status_code == 200
    assert "Psalms and lessons" in review.text and rite in review.text
    assert "Continue without an appointed observance" not in review.text
    assert "Preface" not in review.text
    summary = client.post(PATH, data=dict(data, inline="1"))
    ticket = re.search(r'name="ticket" value="([^"]+)"', summary.text)[1]
    saved = client.post(PATH, data=dict(data, ticket=ticket, quick="1", confirm="1"))
    assert saved.status_code == 302


def test_principal_sunday_is_specific_to_morning_prayer(app):
    with app.app_context():
        day = date(2027, 3, 7)
        principal = {"office.principal": "yes", "office.pair": "lesson_1,gospel"}
        assert readings(EVENING, day, {}) == readings(EVENING, day, principal)
        sunday = readings(MORNING, day, principal)
        assert sunday.keys() == {"lesson_1", "lesson_2", "psalm"}
        assert sunday != readings(MORNING, day, {})
        assert "John" in sunday["lesson_2"] or "Jn" in sunday["lesson_2"]


def test_no_silent_fallback_for_unavailable_propers(app, monkeypatch):
    monkeypatch.setattr(
        "ordinarium.plan_lessons._resolve_lesson_references", lambda *_: {"psalm": None}
    )
    with app.app_context(), pytest.raises(ValueError, match="unavailable"):
        readings(MORNING, date(2027, 1, 6), {"office.holy_day": "yes"})


def test_legacy_creation_and_rite_switch_cannot_bypass_gate(
    auth_client, service_factory, monkeypatch
):
    client, owner = auth_client
    monkeypatch.setattr(service_options, "ENABLED_OFFICES", ())
    service_factory(owner, 95, service_date="2027-01-05")
    data = dict(rite=MORNING, service_date="2027-01-05", autosave="1")
    for url in ("/services", "/services/new"):
        assert client.post(url, data=data).status_code == 400
    response = client.patch("/service/95", data=data)
    assert response.status_code == 400 and "Daily Office" in response.json["error"]
