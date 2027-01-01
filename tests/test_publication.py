import re
from ordinarium.db import get_database_gateway
from ordinarium.text_overrides import upsert_user_text_override
from test_reading_rendering import readings
from test_text_override_rendering import _canonical_text

PATH = "/service/810/publish"


def form(page):
    assert page.status_code == 200
    data = dict(
        re.findall('name="(request_id|version|stamp)" value="([^"]*)"', page.text)
    )
    return dict(
        data,
        action="publish",
        accepted=re.findall('name="accepted" value="([^"]+)"', page.text),
    )


def fixed_link(app):
    with app.app_context():
        rows = get_database_gateway().fetch_all(
            "select share_uuid from service_links where service_id=810 and edition_id is not null"
        )
        assert len(rows) == 1
        return "/share/" + rows[0]["share_uuid"]


def test_publish_named_without_restore_and_retry(
    app, auth_client, service_factory, user_factory
):
    client, owner = auth_client
    service_factory(owner, 810, service_date="2027-03-07")
    service_factory(
        user_factory(email="another@example.org"), 811, service_date="2027-03-07"
    )
    assert client.get("/service/811/publish").status_code == 404
    assert client.get(PATH + "?version=987654").status_code == 404
    url = "/service/810/custom-element"
    custom = client.post(
        url, data=dict(title="Welcome", text="First greeting", autosave=1)
    ).json["custom_id"]
    assert (
        client.post(
            "/service/810/history",
            data=dict(action="name", label="Internal label", revision=1),
        ).status_code
        == 302
    )
    with app.app_context():
        db = get_database_gateway()
        version = db.fetch_one(
            "select id from service_history where kind='named' and service_id=810"
        )["id"]
    assert client.post(
        url,
        data=dict(custom_id=custom, title="Welcome", text="Draft greeting", autosave=1),
    ).json["ok"]
    saved = client.get(PATH + f"?version={version}")
    assert "First greeting" in saved.text and "Draft greeting" not in saved.text
    data = form(saved)
    for _ in range(2):
        assert client.post(PATH, data=data).status_code == 302
    assert "Draft greeting" in client.get("/service/810/view").text
    link = fixed_link(app)
    response = app.test_client().get(link)
    assert "First greeting" in response.text and "Internal label" not in response.text
    assert "Fixed version" in response.text and "Updated" in response.text
    assert (
        response.cache_control.no_store
        and response.headers["Referrer-Policy"] == "no-referrer"
    )
    with app.app_context():
        raw = get_database_gateway().fetch_one(
            "select payload from service_editions where service_id=810"
        )["payload"]
        for value in (
            "Internal label",
            "Draft greeting",
            "planning_metadata",
            "service_option_values",
            "user_id",
        ):
            assert value not in raw


def test_fixed_live_change_and_stale_preview(app, auth_client, service_factory):
    client, owner = auth_client
    service_factory(owner, 810, service_date="2027-03-07")
    live = client.post("/service/810/share").json["share_url"]
    before = form(client.get(PATH))

    def change(text):
        with app.app_context():
            row = _canonical_text(
                "ordinarium",
                filter_type="rite",
                filter_content="Renewed Ancient Text",
                title="The Prayer of Consecration",
            )
            upsert_user_text_override(owner, row["id"], text)

    change("First house wording")
    assert client.post(PATH, data=before).status_code == 409
    assert client.post(PATH, data=form(client.get(PATH))).status_code == 302
    fixed = fixed_link(app)
    reader = app.test_client()
    for path in [fixed, live]:
        assert "First house wording" in reader.get(path).text
    change("New house wording")
    assert "First house wording" in reader.get(fixed + "?season=Easter").text
    page = reader.get(live)
    assert "New house wording" in page.text and "Live · follows edits" in page.text


def test_new_restriction_withholds_fixed_text(
    app, auth_client, service_factory, monkeypatch
):
    from ordinarium.scripture import FULL_TEXT

    client, owner = auth_client
    service_factory(
        owner,
        810,
        service_date="2027-03-07",
        lesson_overrides=readings(gospel="John 3:16"),
    )
    data = form(client.get(PATH))
    assert data["accepted"]
    assert client.post(PATH, data=dict(data, accepted=[])).status_code == 409
    assert client.post(PATH, data=data).status_code == 302
    fixed = fixed_link(app)
    assert "For God so loved" in app.test_client().get(fixed).text
    monkeypatch.delitem(FULL_TEXT, "WEB")
    denied = app.test_client().get(fixed)
    assert denied.status_code == 409 and "For God so loved" not in denied.text
