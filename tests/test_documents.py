import io
import os
from pathlib import Path
import re

from docx import Document
from PIL import Image
from ordinarium.db import get_db, get_database_gateway
from ordinarium.documents import layout_for

PREFS = "/settings/documents"
PATH = "/service/731/documents"


def logo():
    image = io.BytesIO()
    Image.new("RGB", (100, 200), "maroon").save(image, "PNG")
    image.seek(0)
    return image, "seal.png"


def stamp(response):
    assert response.status_code == 200
    return re.search('name="stamp" value="([^"]+)"', response.text)[1]


def test_doc_defaults(app, auth_client, service_factory, user_factory):
    client, owner = auth_client
    other = user_factory(email="other@example.com")
    service_factory(owner, 731, service_date="2027-03-07")
    service_factory(other, 732)
    assert client.get("/service/732/documents").status_code == 404
    assert client.post(PREFS + "?scope=template:x").status_code == 404
    assert client.post(PREFS + "?scope=parish:test").status_code == 404
    with app.app_context():
        db = get_db()
        db.execute("insert into parishes values('test',?,'The parish','UTC')", (owner,))
        db.execute(
            "insert into parish_memberships values ('test',?,'active')", (owner,)
        )
        db.execute(
            "insert into service_templates(id,user_id,name,rite,configuration) values ('x',?,'Sunday','Renewed Ancient Text','{}')",
            (owner,),
        )
        db.execute(
            """update services set planning_metadata='{"template_id":"x"}' where id=731"""
        )
        db.commit()
    for scope, values in [
        ("parish:test", dict(name="Trinity", font="Arial", size="14", logo=logo())),
        ("personal", dict(font="Georgia", size="16")),
        ("template:x", dict(size="18")),
    ]:
        result = client.post(PREFS + "?scope=" + scope + "&extra=unused", data=values)
        assert result.status_code == 302
        expected = PREFS if scope == "personal" else PREFS + "?scope=" + scope
        assert result.location == expected
    with app.app_context():
        values = layout_for(get_database_gateway(), owner, 731)
        assert (
            values["name"] == "Trinity"
            and values["font"] == "Georgia"
            and values["size"] == "18"
        )
        assert values["logo"].startswith("iVBOR")
    assert (
        client.post(PREFS, data={"font": "url(http://example.org)"}).status_code == 400
    )
    assert (
        client.post(PREFS, data={"logo": (io.BytesIO(b"fake"), "seal.png")}).status_code
        == 400
    )
    assert client.post(PREFS, data={"action": "reset"}).status_code == 302
    with app.app_context():
        assert layout_for(get_database_gateway(), owner, 731)["font"] == "Arial"


def test_prepared_download(app, auth_client, service_factory, monkeypatch):
    client, owner = auth_client
    service_factory(owner, 731, service_date="2027-03-07")
    assert (
        client.post(
            PREFS,
            data=dict(
                name="Trinity",
                header="Worship",
                footer="Week by week",
                numbers="on",
                logo=logo(),
            ),
        ).status_code
        == 302
    )
    page = client.get(PATH)
    assert "Liberation Sans" in client.post(PATH, data=dict(font="Arial")).text
    assert "Sunday, March 7, 2027" in page.text
    values = dict(format="docx", size="14", paper="a4", breaks="sections")
    stale = client.post(PATH, data=dict(values, action="download", stamp=stamp(page)))
    assert "choices changed" in stale.text
    result = client.post(PATH, data=dict(values, action="download", stamp=stamp(stale)))
    assert result.data.startswith(b"PK"), result.data[:150]
    doc = Document(io.BytesIO(result.data))
    assert doc.styles["LiturgyBody"].font.size.pt == 14
    assert round(doc.sections[0].page_width.mm) == 210
    assert doc.sections[0].header.paragraphs[0].text == "Worship"
    assert "Week by week" in doc.sections[0].footer.paragraphs[0].text
    assert "PAGE" in doc.sections[0].footer._element.xml
    assert len(doc.inline_shapes) == 1
    assert any(p.paragraph_format.page_break_before for p in doc.paragraphs)
    direct = Document(io.BytesIO(client.get("/service/731/export.docx").data))
    assert direct.styles["LiturgyBody"].font.size.pt == 11
    captured = {}

    def hosted(ext, payload):
        captured.update(payload)
        return b"PK"

    monkeypatch.setattr("ordinarium.text_routes.render_document", hosted)
    app.config["DOCUMENT_SERVICE_URL"] = "http://documents.internal/render"
    client.get("/service/731/export.docx")
    assert captured["context"]["layout"]["name"] == "Trinity"
    client.get("/service/731/export.pdf")
    assert "running(docHeader)" in captured["html"]
    app.config["DOCUMENT_SERVICE_URL"] = ""
    pdf = client.post(PATH, data=dict(action="download", stamp=stamp(page)))
    assert pdf.data.startswith(b"%PDF")
    if folder := os.getenv("DOCUMENT_CHECKS"):
        Path(folder, "default.pdf").write_bytes(pdf.data)
        Path(folder, "default.docx").write_bytes(result.data)


def test_prepared_reference_review_is_scoped_to_this_file(
    app, auth_client, service_factory
):
    from test_reading_rendering import readings
    from test_service_review import approval

    client, owner = auth_client
    service_factory(
        owner,
        731,
        service_date="2027-03-07",
        lesson_overrides=readings(gospel="John 3:16a"),
    )
    values = dict(format="docx", header="Only this file", size="16")
    page = client.post(PATH, data=values)
    assert "Use only the reference" in page.text
    assert (
        "Confirm each finding"
        in client.post(
            PATH, data=dict(values, action="download", stamp=stamp(page))
        ).text
    )
    accepted = dict(values, action="download", **approval(page))
    result = client.post(PATH, data=accepted)
    doc = Document(io.BytesIO(result.data))
    assert doc.sections[0].header.paragraphs[0].text == "Only this file"
    assert client.get("/service/731/export.docx").status_code == 302
    with app.app_context():
        db = get_db()
        db.execute("update services set revision=revision+1 where id=731")
        db.commit()
    assert "choices changed" in client.post(PATH, data=accepted).text


def test_empty_service_returns_to_review(app, auth_client, service_factory):
    import json

    client, owner = auth_client
    with app.app_context():
        disabled = [
            f"text:{row[0]}"
            for row in get_db().execute("select id from texts where type='ordinarium'")
        ]
    service_factory(owner, 731, text_disabled=json.dumps(disabled))
    for response in (
        client.get(PATH, follow_redirects=True),
        client.post(
            PATH, data=dict(action="download", format="docx"), follow_redirects=True
        ),
    ):
        assert response.status_code == 200
        assert "No liturgy is available" in response.text
