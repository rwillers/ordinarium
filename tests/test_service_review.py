import re
from ordinarium.db import get_db
from test_reading_rendering import readings


def approval(page):
    return dict(
        stamp=re.search('name="stamp" value="([^"]+)"', page.text)[1],
        accepted=re.findall('name="accepted" value="([^"]+)"', page.text),
    )


def test_check_before_output(app, auth_client, service_factory, user_factory):
    client, owner = auth_client
    service_factory(
        owner,
        881,
        service_date="2027-03-07",
        lesson_overrides=readings(gospel="John 3:16a"),
    )
    path = "/service/881"
    assert client.post(path + "/share").status_code == 409
    assert client.get(path + "/export.docx").location.endswith(
        "/review?destination=word"
    )
    review = path + "/review?destination=word"
    page = client.get(review)
    assert page.cache_control.no_store and "Sunday, March 7, 2027" in page.text
    choice = approval(page)
    with app.app_context():
        db = get_db()
        db.execute("update services set revision=revision+1 where id=881")
        db.commit()
    assert (
        "service changed"
        in client.post(review, data=choice, follow_redirects=True).text
    )
    assert client.post(path + "/share").status_code == 409
    download = client.post(review, data=approval(client.get(review)))
    assert download.data.startswith(b"PK")
    assert client.get(path + "/export.docx").status_code == 302
    assert client.post(path + "/share").status_code == 409
    review = path + "/review?destination=share"
    page = client.post(review, data=approval(client.get(review)), follow_redirects=True)
    assert "Ready to continue" in page.text
    assert client.post(path + "/share").status_code == 200
    word = path + "/review?destination=word"
    assert client.post(word, data=approval(client.get(word))).data.startswith(b"PK")
    assert client.post(path + "/share").status_code == 200
    service_factory(
        user_factory(email="other@example.org"), 882, service_date="2027-03-07"
    )
    assert client.get("/service/882/review").status_code == 404


def test_blocks_unresolved(auth_client, service_factory):
    client, owner = auth_client
    service_factory(owner, 883, service_date="2027-03-07")
    path = "/service/883"
    assert client.post(
        path + "/custom-element",
        data=dict(title="Welcome", text="Hello {{name}}", autosave="1"),
    ).json["ok"]
    page = client.get(path + "/review")
    assert "unresolved" in page.text
    assert "Save review" not in page.text
    assert client.get(path + "/export.pdf").status_code == 302
    assert client.post(path + "/share").status_code == 409


def test_live_link_and_queued_creation_recheck(
    app, auth_client, service_factory, monkeypatch
):
    from ordinarium import service_pco_routes as pco

    client, owner = auth_client
    service_factory(owner, 885, service_date="2027-03-07")
    share = client.post("/service/885/share").json["share_url"]
    assert client.post(
        "/service/885/custom-element",
        data=dict(title="Welcome", text="Hello {{name}}", autosave="1"),
    ).json["ok"]
    response = app.test_client().get(share)
    assert response.status_code == 409 and "Welcome" not in response.text

    def unexpected(*args, **kwargs):
        raise AssertionError("No remote actions before the service is corrected")

    monkeypatch.setattr(pco, "complete_pco_plan_operation", unexpected)
    with app.app_context():
        result = pco._execute_pco_batch_row(
            dict(service_id=885, index=0, mode="create_new", review_revision="old"),
            owner,
            "token",
            "base",
            "10:00",
            "0",
            None,
            {885: dict(service_date="2027-03-07")},
            {},
            set(),
        )
        assert result["status"] == "failed" and "Review service" in result["error"]
