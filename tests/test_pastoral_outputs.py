import pytest
from ordinarium.special import AST
from ordinarium.editions import resolve_edition, frozen_payload
from ordinarium.pco_sync import _load_service_plan, build_pco_item_payloads
from test_date_review import ticket, PATH


@pytest.mark.parametrize(
    "slug,person,marker",
    [
        ("burial", "deceased", "Commendation"),
        ("marriage", "bride", "The Consent"),
        ("baptism", "adults", "Presentation for Baptism"),
    ],
)
def test_pastoral_outputs(slug, person, marker, app, auth_client, service_factory):
    client, owner = auth_client
    data = dict(rite="special:" + slug, service_date="2027-05-09")
    review = client.post(PATH, data=data)
    assert review.status_code == 200
    saved = client.post(PATH, data=dict(ticket=ticket(review), confirm=1))
    assert saved.status_code == 302
    path = saved.location
    sid = int(path.split("/")[-1])
    private = {"special.person_" + person: "Test Person"}

    def change(options):
        response = client.post(
            path + "/service-options", json=dict(option_values=options)
        )
        assert response.status_code == 200, response.text

    change(private)

    def offline():
        info = client.post(path + "/offline").json
        return client.post(path + "/offline", data={"stamp": info["stamp"]}).json[
            "html"
        ]

    assert "Test Person" not in offline()
    with app.app_context():
        assert "Test Person" not in str(
            frozen_payload(resolve_edition(sid, owner, "share"))
        )
        assert "Test Person" not in str(
            build_pco_item_payloads(_load_service_plan(sid, owner)[1])
        )
    change({"special.include_names": "show"})
    assert "Test Person" in offline()
    with app.app_context():
        items = _load_service_plan(sid, owner)[1]
        assert marker in str(items)
        assert "Test Person" in str(build_pco_item_payloads(items))
        assert len(items) == len({r["token"] for r in items})
        for audience in ("celebrant", "reader", "musician", "order", "bulletin"):
            edition = resolve_edition(sid, owner, "word", audience=audience)
            assert not edition["blocked"] and edition["context"]["ordinaries"]
            assert "{{ pastoral_" not in str(edition)
    for suffix in ("", "/view", "/export.docx", "/export.pdf"):
        response = client.get(path + suffix)
        assert response.status_code == 200, suffix
    assert "Test Person" in client.get(path + "/view").text
    change({"special.person_" + person: "New Person"})
    assert "New Person" not in client.get(path + "/view").text


def test_burial_communion_and_appointments(auth_client, service_factory):
    client, owner = auth_client
    service_factory(
        owner,
        391,
        rite=AST,
        service_date="2027-05-09",
        season="Easter",
        service_option_values={
            "special.rite": "burial",
            "special.burial_communion": "yes",
            "special.burial_age": "child",
        },
    )
    view = client.get("/service/391/view").text
    assert "life is changed" in view
    assert "John 6:37" in view
    assert (
        client.patch(
            "/service/391", data=dict(autosave=1, service_date="2027-03-26")
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/service/391/service-options",
            json={"option_values": {"special.burial_gospel": "omit"}},
        ).status_code
        == 400
    )


def test_wedding_appointments_and_signing(auth_client, service_factory):
    client, owner = auth_client
    service_factory(
        owner,
        392,
        rite=AST,
        title="Holy Matrimony",
        service_date="2027-05-09",
        season="Easter",
        service_option_values={
            "special.rite": "marriage",
            "special.marriage_communion": "yes",
        },
    )
    assert "love of wife and husband" in client.get("/service/392/view").text
    assert (
        client.post(
            "/service/392/service-options",
            json={"option_values": {"special.marriage_service": "banns"}},
        ).status_code
        == 200
    )
    view = client.get("/service/392/view").text
    assert "Banns of Marriage" in view and "love of wife and husband" not in view


def test_baptism_commissioned_deacon(app, auth_client, service_factory):
    client, owner = auth_client
    service_factory(
        owner,
        393,
        rite=AST,
        title="Holy Baptism",
        service_date="2027-05-09",
        season="Easter",
        service_option_values={
            "special.rite": "baptism",
            "special.baptism_leader": "deacon",
            "special.baptism_greeting": "seasonal",
        },
    )
    with app.app_context():
        items = _load_service_plan(393, owner)[1]
        collect = next(r for r in items if r["title"] == "The Collect of the Day")
        assert "Deacon" in collect["text"] and "Celebrant" not in collect["text"]
        assert "The Offertory" not in str(items)


@pytest.mark.parametrize("slug", ["marriage", "burial"])
def test_weekday_review_and_parish_title(auth_client, service_factory, slug):
    client, owner = auth_client
    review = client.post(
        PATH, data=dict(rite="special:" + slug, service_date="2027-05-11")
    )
    assert review.status_code == 200
    assert "Continue without an appointed observance" not in review.text
    service_factory(
        owner,
        394,
        rite=AST,
        title="Parish service",
        service_date="2027-05-09",
        season="Easter",
        service_option_values={"special.rite": slug},
    )
    response = client.patch(
        "/service/394", data=dict(autosave=1, service_date="2027-05-11")
    )
    assert response.json["service_title"] == "Parish service"
