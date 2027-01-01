import re
from ordinarium.db import get_db
from ordinarium.service_defaults import DEFAULT_RITE

PATH = "/services/review-dates"


def ticket(response):
    assert response.status_code == 200
    return re.search(rb'name="ticket" value="([^"]+)"', response.data)[1].decode()


def test_review_rechecks_inputs_and_replay(app, auth_client):
    client, owner = auth_client
    data = dict(service_date="2027-03-07", rite=DEFAULT_RITE, inline="1")
    initial = client.post(PATH, data=data)
    assert b"Lent" in initial.data and b"Collect" in initial.data
    assert (
        "Sunday, March 7, 2027"
        in client.post(PATH, data=dict(service_date="2027-03-07")).text
    )
    changed = client.post(
        PATH,
        data=dict(
            data,
            inline="",
            quick="1",
            ticket=ticket(initial),
            service_date="2027-03-14",
        ),
    )
    assert b"choices changed" in changed.data
    confirm = dict(confirm="1", ticket=ticket(changed))
    for _ in range(2):
        response = client.post(PATH, data=confirm)
        assert response.status_code == 302
    with app.app_context():
        rows = (
            get_db()
            .execute("select service_date from services where user_id=?", (owner,))
            .fetchall()
        )
        assert [r[0] for r in rows] == ["2027-03-14"]


def test_unavailable_selection(auth_client):
    client, _ = auth_client
    first = client.post(
        PATH, data=dict(service_date="2027-03-28", observance_handle="wrong")
    )
    for _ in range(2):
        assert b"observance is unavailable" in first.data
        first = client.post(PATH, data=dict(ticket=ticket(first), confirm="1"))


def test_copied_readings_are_explicit_and_private(
    app, auth_client, service_factory, user_factory
):
    client, owner = auth_client
    service_factory(
        owner, 89, service_date="2027-03-07", lesson_overrides={"gospel": "John 1:1"}
    )
    service_factory(user_factory(email="outsider@example.com"), 90)
    data = dict(
        mode="copy",
        service_date="2027-03-28",
        fields=["lesson_overrides"],
        from_service_id="89",
    )
    assert client.post(PATH, data=dict(data, from_service_id="90")).status_code == 400
    first = client.post(PATH, data=data)
    assert "Explicit override" in first.text and "John 1:1" in first.text
    saved = client.post(PATH, data=dict(ticket=ticket(first), confirm="1"))
    assert saved.status_code == 302
    assert "John 1:1" in client.get(saved.location + "/view").text


def test_no_appointment_needs_explicit_consent(auth_client):
    client, _ = auth_client
    first = client.post(PATH, data=dict(service_date="2027-03-09"))
    assert 'name="accept_0"' in first.text
    data = dict(ticket=ticket(first), confirm="1")
    assert client.post(PATH, data=data).status_code == 200
    assert client.post(PATH, data=dict(data, accept_0="1")).status_code == 302


def test_review_honors_calendar_transfer_and_alternate(app, auth_client, monkeypatch):
    from ordinarium import liturgical_calendar

    # Simulate a calendar edition moving a feast to an existing Sunday.
    with app.app_context():
        holidays = list(liturgical_calendar._load_holidays())
    moved = dict(next(r for r in holidays if r["handle"] == "Annunciation"), date="4/4")
    monkeypatch.setattr(
        liturgical_calendar,
        "_load_holidays",
        lambda: [r for r in holidays if r["handle"] != "Annunciation"] + [moved],
    )
    client, _ = auth_client
    page = client.post(
        PATH, data=dict(service_date="2027-04-04", observance_handle="Annunciation")
    )
    assert 'name="handle_0"' in page.text and "Annunciation" in page.text
    saved = client.post(PATH, data=dict(ticket=ticket(page), confirm="1"))
    assert saved.status_code == 302
    assert "Annunciation" in client.get(saved.location).text
