from ordinarium.worship import prepare_reader


def test_resolved_reader_identity():
    context = {
        "rite": "Renewed Ancient Text",
        "service_date": "2027-03-27",
        "ordinaries": [
            dict(token="text:2", title="Lesson", text="First"),
            dict(token="text:2", title="Lesson", text="Second"),
        ],
    }
    version = prepare_reader(context)
    assert [r["reader_token"] for r in context["ordinaries"]] == [
        "text:2#1",
        "text:2#2",
    ]
    context["generated_at_display"] = "Later"
    assert prepare_reader(context) == version
    context["ordinaries"][1]["text"] = "Revised house use"
    assert prepare_reader(context) != version


def test_celebrate_belongs_only_to_the_owner(auth_client, service_factory):
    client, owner = auth_client
    service_factory(owner, 710, service_date="2027-03-07")
    share = client.post("/service/710/share").json["share_url"]
    view = client.get("/service/710/view").text
    assert "data-celebrate" in view and f'data-reader-key="{owner}:710"' in view
    assert "data-reader-token=" in view
    for path in (share, "/sample", "/service/710/edit-liturgy"):
        response = client.get(path)
        assert response.status_code == 200
        assert "data-celebrate" not in response.text
        assert "data-reader-token=" not in response.text
