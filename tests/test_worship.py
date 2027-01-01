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


def test_cue_tags_are_conservative():
    from ordinarium.worship import reader_cues

    row = dict(reader_token="text:1#1", type="ordinarium")
    html = (
        "<p><em>The Celebrant prays the Collect.</em></p>"
        "<p><em>Silence may follow.</em></p>"
        '<p><em>People</em><span class="trailing-indent"><strong>Amen.</strong></span></p>'
        "<p><em>The Celebrant says</em> The Lord be with you.</p>"
        "<p><em>Text unavailable.</em></p>"
    )
    marked = reader_cues(html, row)
    assert marked.count("data-reader-cue") == 3
    assert '<p data-reader-cue="direction"><em>The Celebrant' in marked
    assert '<p data-reader-cue="rubric"><em>Silence' in marked
    assert '<p data-reader-cue="role"><em>People' in marked
    assert "<p><em>The Celebrant says</em> The Lord be with you.</p>" in marked
    for change in (
        {"type": "custom"},
        {"type": "reading"},
        {"house_use_content": True},
        {"reader_token": None},
    ):
        assert reader_cues(html, dict(row, **change)) == html


def test_offline_reader_ignores_online_link_decoration():
    context = dict(ordinaries=[dict(token="text:1", title="Lesson", text="John 3:16")])
    version = prepare_reader(context)
    context["ordinaries"][0][
        "text"
    ] = "[John 3:16](https://biblia.com/books/esv/Jn3.16)"
    assert prepare_reader(context) == version
