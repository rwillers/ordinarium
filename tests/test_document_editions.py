import io
import os
from pathlib import Path
import pytest
from docx import Document
from ordinarium.db import get_database_gateway
from ordinarium.document_editions import AUDIENCES
from ordinarium.editions import resolve_edition
from test_publication import form
from test_reading_rendering import readings
from test_service_review import approval


@pytest.mark.parametrize("rite", ["Renewed Ancient Text", "Anglican Standard Text"])
def test_five_editions(app, auth_client, service_factory, rite):
    client, owner = auth_client
    service_factory(
        owner,
        755,
        rite=rite,
        service_date="2027-03-07",
        lesson_overrides=readings(gospel="John 3:16"),
    )
    path = "/service/755/documents"
    custom = client.post(
        "/service/755/custom-element",
        data=dict(title="The Sanctus", text="Private planning note", autosave=1),
    ).json["custom_id"]
    with app.app_context():
        for audience in AUDIENCES:
            edition = resolve_edition(755, owner, "pdf", audience=audience)
            assert not edition["blocked"], edition["pending"]
            rows = edition["context"]["ordinaries"]
            text = "\n".join(row["text"] for row in rows)
            assert ("Private planning note" in text) == (audience == "celebrant")
            assert ("For God so loved" in text) == (
                audience in {"celebrant", "reader", "bulletin"}
            )
            if audience == "order":
                assert "John 3:16" in text and "Thanks be to God" not in text
            if audience == "reader":
                assert len(rows) == 4
                assert "Thanks be to God." in text and "Reference only" in text
            if audience == "bulletin":
                assert "the Celebrant is to hold" not in text
                assert (
                    "And with your spirit" in text
                    and "The Celebrant then says" not in text
                )
            if audience == "musician":
                assert "Next ·" in text and "Holy, Holy, Holy" in text
        chosen = resolve_edition(
            755, owner, "word", audience="reader", selected=[rows[-1]["token"]]
        )
        assert len(chosen["context"]["ordinaries"]) == 1
        chosen = resolve_edition(
            755, owner, "word", audience="bulletin", selected=[f"custom:{custom}"]
        )
        assert any(
            r["text"] == "Private planning note"
            for r in chosen["context"]["ordinaries"]
        )
    for audience in AUDIENCES:
        for ext in ("pdf", "docx"):
            values = dict(format=ext, audience=audience)
            preview = client.post(path, data=values)
            doc = client.post(
                path, data=dict(values, action="download", **approval(preview))
            )
            assert doc.data.startswith(b"PK" if ext == "docx" else b"%PDF"), (
                audience,
                ext,
                doc.data[:200],
            )
            if ext == "docx":
                document = Document(io.BytesIO(doc.data))
                paragraphs = "\n".join(p.text for p in document.paragraphs)
                assert ("Private planning note" in paragraphs) == (
                    audience == "celebrant"
                )
            if folder := os.getenv("DOCUMENT_CHECKS"):
                Path(folder, f"{rite[0]}-{audience}.{ext}").write_bytes(doc.data)


def test_frozen_document_and_public_agree(
    app, auth_client, service_factory, user_factory
):
    client, owner = auth_client
    service_factory(owner, 756, service_date="2027-03-07")
    path = "/service/756/publish"
    endpoint = "/service/756/custom-element"
    custom = client.post(
        endpoint, data=dict(title="Hymn", text="First hymn", autosave=1)
    ).json["custom_id"]
    values = dict(
        audience="bulletin",
        for_audience="bulletin",
        section=f"custom:{custom}",
        layout_override="1",
        header="First header",
    )
    preview = client.post(path, data=dict(values, action="preview"))
    assert client.post(path, data=dict(values, **form(preview))).status_code == 302
    with app.app_context():
        link = get_database_gateway().fetch_one(
            "select edition_id,share_uuid,label from service_links where service_id=756"
        )
    assert link["label"] == "Current service"
    assert (
        "Fixed version · Congregational bulletin"
        in client.get("/service/756/links").text
    )
    client.post(
        endpoint,
        data=dict(custom_id=custom, title="Hymn", text="Second hymn", autosave=1),
    )
    client.post("/settings/documents", data=dict(header="New header"))
    shared = app.test_client().get("/share/" + link["share_uuid"])
    assert "First hymn" in shared.text and "Second hymn" not in shared.text
    assert "Congregational bulletin" in shared.text
    url = f"/service/756/documents/{link['edition_id']}.docx"
    doc = Document(io.BytesIO(client.get(url).data))
    assert doc.sections[0].header.paragraphs[0].text == "First header"
    assert any("First hymn" in p.text for p in doc.paragraphs)
    assert not any("Second hymn" in p.text for p in doc.paragraphs)
    other = user_factory(email="different@example.com")
    with client.session_transaction() as session:
        session["_user_id"] = str(other)
    assert client.get(url).status_code == 404


def test_vigil_and_procession_choices(app, auth_client, service_factory):
    _, owner = auth_client
    service_factory(
        owner,
        757,
        service_date="2027-03-27",
        observance_handle="EasterEve",
        lesson_overrides=readings(
            vigil_psalm="Psalm 114",
            **{"lesson_1:1": "Genesis 1:1", "psalm:1": "Psalm 23"},
        ),
    )
    service_factory(
        owner,
        758,
        service_date="2027-03-21",
        observance_handle="PalmSunday",
        lesson_overrides=readings(procession_gospel="John 3:16a"),
    )
    with app.app_context():
        vigil = resolve_edition(
            757,
            owner,
            "pdf",
            audience="reader",
            selected=["reading:psalm:1", "reading:vigil_psalm"],
        )
        assert [r["token"] for r in vigil["context"]["ordinaries"]] == [
            "reading:psalm:1",
            "reading:vigil_psalm",
        ]
        assert {s["key"] for s in vigil["sources"]} == {"psalm:1", "vigil_psalm"}
        palm = resolve_edition(
            758,
            owner,
            "word",
            audience="reader",
            selected=["reading:procession_gospel"],
        )
        assert len(palm["context"]["ordinaries"]) == 1
        assert "Reference only" in palm["context"]["ordinaries"][0]["text"]
        assert any(i.get("fallback") for i in palm["pending"])


def test_empty_reader_is_blocked_even_on_direct_post(auth_client, service_factory):
    client, owner = auth_client
    service_factory(owner, 759, service_date="2027-03-07")
    values = dict(audience="reader", for_audience="reader")
    url = "/service/759/publish"
    page = client.post(url, data=dict(values, action="preview"))
    assert "Select at least one section" in page.text
    assert client.post(url, data=dict(values, **form(page))).status_code == 409
