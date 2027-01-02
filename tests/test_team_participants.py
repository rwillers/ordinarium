from team_helpers import shared, member
from test_team_ministry import switch
from ordinarium.db import get_database_gateway
from ordinarium import team_participants as tp

URL = "/team/services/911/participants"


def setup_roster(app, auth_client, user_factory, monkeypatch):
    client, owner = auth_client
    parish = shared(app, owner)
    delegate = user_factory(
        email="delegate@example.org", feature_flags={"pco_sync": True}
    )
    member(app, parish, delegate, "viewer")
    state = dict(scope="services", org="8", plan="15", calls=[])

    with app.app_context():
        get_database_gateway().execute(
            "insert into pco_connections(user_id,access_token,scope) values(?,'synthetic','services')",
            (delegate,),
        )

    def connection(user_id, db):
        assert user_id == delegate
        return dict(scope=state["scope"], access_token="synthetic", version=1)

    def read(method, base, path, token, params):
        assert method == "GET" and token == "synthetic"
        state["calls"].append(path)
        if state.get("error"):
            raise tp.PcoApiError("SENSITIVE", state["error"])
        row = dict(id=state["plan"], attributes=dict(title="Sunday service"))
        if path == "/services/v2":
            return dict(data=dict(id=state["org"], attributes=dict(name="Parish")))
        if path.endswith("/service_types"):
            return dict(data=[dict(id="14", attributes=dict(name="Sunday"))])
        if path.endswith("/plans"):
            return dict(data=[row])
        if path.endswith("/team_members"):
            if state.get("disconnect"):
                get_database_gateway().execute(
                    "delete from pco_connections where user_id=?", (delegate,)
                )
            return dict(
                data=[
                    dict(
                        id="55",
                        attributes=dict(
                            name="Remote Person",
                            team_position_name="First lesson",
                            status="D",
                        ),
                    )
                ]
            )
        return dict(data=row)

    monkeypatch.setattr(tp, "get_valid_pco_connection", connection)
    monkeypatch.setattr(tp, "api_request", read)

    def post(action, **kwargs):
        return client.post(
            URL, data=dict(action=action, **kwargs), follow_redirects=True
        )

    assert post("request", member=delegate).status_code == 200
    with app.app_context():
        grant = tp.delegate(dict(id=parish))["grant_id"]
    assert post("consent", grant=grant).status_code == 404
    switch(client, delegate)
    assert "Connected to Parish" in post("consent", grant=grant).text
    assert post("types", grant=grant).status_code == 404
    switch(client, owner)
    assert "Sunday" in post("types", grant=grant).text
    assert "Sunday service" in post("plans", grant=grant, type_id="14").text
    data = dict(grant=grant, type_id="14", plan_id="15")
    assert "Check team" in post("link", **data).text
    return post, data, state, delegate


def test_link_and_revoke(app, auth_client, user_factory, monkeypatch):
    client, owner = auth_client
    post, data, state, delegate = setup_roster(
        app, auth_client, user_factory, monkeypatch
    )
    assert (
        "Vacancy added"
        in post("vacancy", ministry="reader", position="First lesson").text
    )
    result = post("check", **data)
    assert (
        "Remote Person · Declined" in result.text
        and "no-store" in result.headers["Cache-Control"]
    )
    with app.app_context():
        key = tp.assignments(911)[0]["id"]
    assert "selected" in post("match", **data, assignment=key, remote="55").text
    with app.app_context():
        db = get_database_gateway()
        assert (
            db.fetch_one("select * from ministry_roster_links")["assignment_id"] == key
        )
        assert tp.assignments(911)[0]["user_id"] is None
    state["plan"] = "16"
    assert "no longer matches" in post("check", **data).text
    data["plan_id"] = "16"
    assert "Previous roster matches" in post("link", **data).text
    with app.app_context():
        assert not get_database_gateway().fetch_one(
            "select * from ministry_roster_links"
        )
    switch(client, delegate)
    assert "Check team" not in client.get(URL).text
    assert post("check", **data).status_code == 404
    post("revoke", grant=data["grant"])
    switch(client, owner)
    assert post("check", **data).status_code == 409
    with app.app_context():
        assert not tp._plan(get_database_gateway(), 911)
        assert tp.assignments(911)[0]["status"] == "vacant"


def test_lookup_failures(app, auth_client, user_factory, monkeypatch):
    post, data, state, delegate = setup_roster(
        app, auth_client, user_factory, monkeypatch
    )
    state["error"] = 429
    result = post("check", **data)
    assert "Planning Center is busy" in result.text and "SENSITIVE" not in result.text
    state["error"] = None
    state["org"] = "333"
    assert "organization changed" in post("check", **data).text
    assert state["calls"][-1] == "/services/v2"
    state["scope"] = "people"
    state["calls"].clear()
    assert "Services access" in post("check", **data).text
    assert not state["calls"]


def test_lookup_disconnect_during_request(app, auth_client, user_factory, monkeypatch):
    post, data, state, delegate = setup_roster(
        app, auth_client, user_factory, monkeypatch
    )
    state["disconnect"] = True
    result = post("check", **data)
    assert result.status_code == 409 and "Remote Person" not in result.text
    with app.app_context():
        assert tp._plan(get_database_gateway(), 911)["checked_at"] is None
