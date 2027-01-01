import json, re
from ordinarium.db import get_db


def test_suggestions_boundaries_overlap_and_opt_out(app, auth_client, service_factory):
    client, owner = auth_client
    service_factory(owner, 111, service_option_values={"option": "base"})
    service_factory(owner, 112, service_option_values={"option": "changed"})
    for key in (111, 112):
        assert (
            client.post(
                "/services/templates", data=dict(name=str(key), source_id=key)
            ).status_code
            == 302
        )
    with app.app_context():
        base, overlay = [
            r[0]
            for r in get_db().execute("select id from service_templates order by name")
        ]
    rule = dict(
        template_id=overlay,
        fields="service_option_values",
        season="Lent",
        name="Parish fast",
    )
    path = "/services/presets"
    assert client.post(path, data=rule, follow_redirects=True).status_code == 200
    review = "/services/review-dates"
    data = dict(mode="template", template_id=base)
    for day in ("2027-02-07", "2027-03-21", "2027-03-28"):
        assert (
            "Parish fast"
            not in client.post(review, data=dict(data, service_date=day)).text
        )
    data.update(service_date="2027-03-07")

    def token(page):
        return re.search('name="ticket" value="([^"]+)"', page.text)[1]

    first = client.post(review, data=data)
    assert "Parish fast" in first.text and "option — changed" in first.text
    disabled = client.post(
        review, data=dict(ticket=token(first), preset_0="off", refresh="all")
    )
    assert "option — changed" not in disabled.text
    assert (
        client.post(review, data=dict(ticket=token(disabled), confirm="1")).status_code
        == 302
    )
    with app.app_context():
        value = (
            get_db()
            .execute(
                "select service_option_values from services where service_date='2027-03-07'"
            )
            .fetchone()[0]
        )
        assert json.loads(value) == {"option": "base"}
    client.post(path, data=dict(rule, name="Another"))
    assert "Choose one seasonal preset" in client.post(review, data=data).text
