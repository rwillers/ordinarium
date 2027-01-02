from ordinarium.db import get_db, get_database_gateway
from ordinarium.special import AST
from ordinarium.triduum import links
from team_helpers import shared


def test_fixed_dates(auth_client, app):
    client, owner = auth_client
    data = dict(service_date="2027-03-25", observance_handle="Annunciation")
    assert (
        client.post(
            "/services",
            data=dict(
                data, rite="special:maundy", time="08:00", zone="America/New_York"
            ),
        ).status_code
        == 400
    )
    response = client.post("/services", data=dict(data, rite="special:maundy"))
    assert response.status_code == 302
    with app.app_context():
        row = (
            get_db()
            .execute(
                "select observance_handle,season from services where user_id=?",
                (owner,),
            )
            .fetchone()
        )
        assert tuple(row) == ("MaundyThursday", "Maundy Thursday")
    for day in ("2027-03-26", "2027-03-27"):
        for rite in (AST, "Renewed Ancient Text"):
            assert (
                client.post(
                    "/services", data=dict(service_date=day, rite=rite)
                ).status_code
                == 400
            )
        assert (
            client.post(
                "/services", data=dict(service_date=day, rite="Compline")
            ).status_code
            == 302
        )


def test_triduum_scope(auth_client, service_factory, app):
    client, owner = auth_client

    def options(slug):
        return {"special.rite": slug, "special.linked": "yes"}

    for sid, day, slug in [
        (844, "2027-03-25", "maundy"),
        (845, "2027-03-26", "friday"),
        (846, "2026-04-03", "friday"),
    ]:
        service_factory(
            owner, sid, rite=AST, service_date=day, service_option_values=options(slug)
        )
    parish = shared(app, owner)
    for slug, day in (("friday", "2027-03-26"), ("saturday", "2027-03-27")):
        response = client.post(
            f"/workspaces/{parish}/new", data=dict(day=day, start="special:" + slug)
        )
        assert response.status_code == 302
    with app.app_context():
        db = get_database_gateway()
        teams = db.fetch_all(
            "select id,user_id from services where user_id<0 and service_date like '2027-03-2%' order by service_date"
        )
        assert len(teams) == 2
        first, last = teams
    for item in teams:
        assert client.post(
            f"/service/{item['id']}/service-options",
            headers={"X-Service-Revision": "0"},
            json={"option_values": {"special.linked": "yes"}},
        ).json["ok"]
    with app.app_context():
        db = get_database_gateway()
        assert [
            i["id"] for i in links(db, owner, 844, "2027-03-25", options("maundy"))
        ] == [845]
        assert [
            i["id"]
            for i in links(
                db, first["user_id"], first["id"], "2027-03-26", options("friday")
            )
        ] == [last["id"]]
        assert not links(db, owner, 844, "2027-03-25", {"special.rite": "maundy"})


def test_annunciation_precedence(app):
    from datetime import date
    from ordinarium.liturgical_observances import (
        resolve_observance_options,
        resolve_observance,
    )

    with app.app_context():
        day = date(2027, 3, 25)
        assert [o.handle for o in resolve_observance_options(day)] == ["MaundyThursday"]
        assert resolve_observance(day, "Annunciation").handle == "Annunciation"
        assert "Annunciation" in [
            o.handle for o in resolve_observance_options(date(2027, 4, 5))
        ]


def test_daytime_and_vigil_labels(auth_client):
    client, _ = auth_client
    for slug, name in [
        ("saturday", "Holy Saturday"),
        ("vigil", "The Great Vigil of Easter"),
    ]:
        review = client.post(
            "/services/review-dates",
            data={"service_date": "2027-03-27", "rite": "special:" + slug},
        )
        assert review.status_code == 200
        assert name in review.text
        assert "Anglican Standard Text ·" not in review.text
