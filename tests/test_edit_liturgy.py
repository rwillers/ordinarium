def test_edit_liturgy_owner_only(app, auth_client, user_factory, service_factory):
    client, owner = auth_client
    service_factory(owner, 801, service_date="2027-03-07")
    service_factory(
        user_factory(email="private@example.com"), 802, service_date="2027-03-07"
    )
    path = "/service/801/edit-liturgy"
    assert app.test_client().get(path).status_code == 302
    assert client.get("/service/802/edit-liturgy").status_code == 404
    edit = client.get(path)
    assert edit.status_code == 200
    assert (
        "data-edit-token" in edit.text and "no-store" in edit.headers["Cache-Control"]
    )
    assert client.get(path, headers={"X-Liturgy-Revision": "-1"}).status_code == 409
    assert path in client.get("/service/801").text
    view = client.get("/service/801/view").text
    assert path in view and "data-edit-token" not in view
    link = client.post("/service/801/share").json["share_url"]
    for page in (client.get(link), app.test_client().get(link), client.get("/sample")):
        assert page.status_code == 200
        assert "Edit liturgy" not in page.text
        assert "data-edit-token" not in page.text
