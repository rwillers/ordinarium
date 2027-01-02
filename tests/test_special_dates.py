from ordinarium.db import get_db
from team_helpers import shared
from test_date_review import ticket, PATH

ASH = {"rite": "special:ash", "service_date": "2027-02-10"}


def test_calendar_creation_and_date_guards(app, auth_client):
    client, owner = auth_client
    assert client.get("/observance?date=2027-02-10").json["special"] == {
        "ash": "Ash Wednesday"
    }
    assert (
        client.post("/services", data=dict(ASH, service_date="2027-02-11")).status_code
        == 400
    )
    review = client.post(PATH, data=ASH)
    saved = client.post(PATH, data=dict(ticket=ticket(review), confirm=1))
    assert saved.status_code == 302
    assert (
        client.patch(
            saved.location, data=dict(autosave=1, service_date="2027-02-11")
        ).status_code
        == 400
    )
    assert (
        client.patch(
            saved.location, data=dict(autosave=1, rite="Renewed Ancient Text")
        ).status_code
        == 400
    )
    with app.app_context():
        assert tuple(
            get_db()
            .execute(
                """select service_date,observance_handle,json_extract(service_option_values,'$."special.rite"') from services where user_id=?""",
                (owner,),
            )
            .fetchone()
        ) == ("2027-02-10", "AshWednesday", "ash")


def test_template_and_parish_dates(app, auth_client, service_factory):
    client, owner = auth_client
    pid = shared(app, owner)
    parish = f"/workspaces/{pid}/new"
    assert (
        "appointed date"
        in client.post(parish, data=dict(start="special:ash", day="2027-02-14")).text
    )
    assert (
        client.post(
            parish, data=dict(start="special:ash", day=ASH["service_date"])
        ).status_code
        == 302
    )
    service_factory(
        owner,
        89,
        rite="Anglican Standard Text",
        service_date=ASH["service_date"],
        service_option_values={"special.rite": "ash"},
    )
    assert (
        client.post(
            "/services/templates", data=dict(name="Ash", source_id=89)
        ).status_code
        == 302
    )
    with app.app_context():
        tid = (
            get_db()
            .execute("select id from service_templates where user_id=?", (owner,))
            .fetchone()[0]
        )
    spec = dict(
        rite="Anglican Standard Text",
        mode="template",
        template_id=tid,
        service_date="2027-02-14",
    )
    assert "appointed date" in client.post(PATH, data=spec).text
    assert client.post("/services", data=spec).status_code == 400
    assert (
        client.post(
            "/services", data=dict(spec, service_date=ASH["service_date"])
        ).status_code
        == 302
    )


def test_special_template_keeps_eucharist_defaults(auth_client, app, service_factory):
    client, owner = auth_client
    for sid, name, settings in [
        (803, "Sunday", {}),
        (804, "Ashes", {"special.rite": "ash"}),
    ]:
        service_factory(
            owner,
            sid,
            rite="Anglican Standard Text",
            service_date="2027-02-10",
            service_option_values=settings,
        )
        assert (
            client.post(
                "/services/templates", data=dict(source_id=sid, name=name)
            ).status_code
            == 302
        )
    with app.app_context():
        ids = dict(
            get_db().execute(
                "select name,id from service_templates where user_id=?", (owner,)
            )
        )

    def make_default(name):
        return client.post(
            "/services/templates/" + ids[name], data={"action": "default"}
        )

    assert make_default("Sunday").status_code == 302
    assert make_default("Ashes").status_code == 400
    assert (
        client.post(
            "/settings/parish",
            data=dict(action="create", name="St Mark", zone="America/New_York"),
        ).status_code
        == 302
    )
    assert (
        client.get("/services/templates/" + ids["Ashes"] + "/publish").status_code
        == 400
    )
    with app.app_context():
        assert (
            get_db()
            .execute(
                "select name from service_templates where is_default=1 and user_id=?",
                (owner,),
            )
            .fetchone()[0]
            == "Sunday"
        )


def test_parish_snapshot_preserves_active_anchors(app):
    from ordinarium.planning_defaults import parish_snapshot
    from ordinarium.special import AST

    with app.app_context():
        for slug, key in [
            ("ash", "ashes"),
            ("palm", "passion"),
            ("maundy", "stripping"),
            ("friday", "solemn_collects"),
            ("saturday", "anthem"),
            ("vigil", "lesson_5"),
        ]:
            token = f"special:{slug}:{key}"
            config = dict(
                service=dict(rite=AST),
                service_option_values={"special.rite": slug},
                order_tokens=[
                    token,
                    "custom:42",
                    f"special:{slug}:private",
                    "special:vigil:lesson_2",
                ],
                disabled_tokens=[],
                custom_rows=[dict(id=42, title="Anthem", text="Choir")],
            )
            snapshot = parish_snapshot(config, "test")
            assert snapshot["order_tokens"] == [
                token,
                "custom:" + snapshot["custom_rows"][0]["id"],
            ]
