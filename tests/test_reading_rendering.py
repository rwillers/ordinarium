from ordinarium.pco_sync import _load_service_plan
from ordinarium.service_store import load_service_for_text
from ordinarium.text_export import (
    build_text_export_context,
    render_text_export_html,
)
from io import BytesIO
from zipfile import ZipFile


def readings(**citations):
    return {
        **citations,
        "_readings": {
            key: dict(
                source="WEB",
                mode="custom",
                display="full",
                citation=value,
                portion="long",
            )
            for key, value in citations.items()
        },
    }


def test_channels(app, auth_client, service_factory):
    client, owner = auth_client
    service_factory(
        owner,
        743,
        service_date="2027-03-07",
        lesson_overrides=readings(gospel="John 3:16", psalm="Psalm 23"),
    )
    phrase = "For God so loved"
    import re

    page = client.get("/service/743/review")
    assert "differs from the lectionary" in page.text
    client.post(
        "/service/743/review",
        data={
            "stamp": re.search('name="stamp" value="([^"]+)"', page.text)[1],
            "accepted": re.findall('name="accepted" value="([^"]+)"', page.text),
        },
    )
    share = client.post("/service/743/share").json
    for url in ["/service/743/view", share["share_url"]]:
        html = client.get(url).get_data(as_text=True)
        assert "World English Bible" in html and "Yahweh is my shepherd" in html
        assert (
            html.index("Glory to you")
            < html.index(phrase)
            < html.index("Praise to you")
        )
    with app.test_request_context():
        app.preprocess_request()
        service, data = load_service_for_text(743, owner)
        _, rows = _load_service_plan(743, owner)
        assert phrase not in str(rows) and "John 3:16" in str(rows)
        context = build_text_export_context(
            743, service, data, owner, destination="pdf"
        )
        assert phrase in render_text_export_html(context)
    doc = client.get("/service/743/export.docx")
    assert phrase.encode() in ZipFile(BytesIO(doc.data)).read("word/document.xml")


def test_extra_readings_and_fallback(auth_client, service_factory):
    client, owner = auth_client
    service_factory(
        owner,
        743,
        service_date="2027-03-27",
        observance_handle="EasterEve",
        lesson_overrides=readings(
            vigil_psalm="Psalm 114",
            **{"lesson_1:1": "Genesis 1:1", "psalm:1": "Psalm 23"}
        ),
    )
    html = client.get("/service/743/view").get_data(as_text=True)
    assert html.index("Genesis 1:1") < html.index("Psalm 23") < html.index("Psalm 114")
    service_factory(
        owner,
        744,
        service_date="2027-03-21",
        lesson_overrides=readings(procession_gospel="John 3:16a"),
    )
    assert b"Check the book" in client.get("/service/744/view").data


def test_lectionary_names_and_house_use():
    from ordinarium.scripture import resolve_passage
    from ordinarium.reading_rendering import with_reading_text

    assert resolve_passage("I Corinthians (1:3-9)", "WEB", "full", "owner").text
    assert (
        with_reading_text("Read John 3:16\n\nLocal response", "John 3:16", "Passage")
        == "Read John 3:16\n\nPassage\n\nLocal response"
    )
