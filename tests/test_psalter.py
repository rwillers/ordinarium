import json
import pytest

from ordinarium.office_lectionary import _MONTHLY, _tables
from ordinarium.psalter import GLORIA, corpus, portions, psalm_text
from ordinarium.scripture import resolve_passage
from ordinarium.db import get_db


def test_all_office_psalms_can_be_rendered():
    for ref in {r["psalms"] for r in _tables().values()} | {
        s for pair in _MONTHLY.values() for s in pair
    }:
        assert psalm_text(ref)
    assert portions("Psalm (69:6-14,21-22)") == {"69": [*range(6, 15), 21, 22]}
    assert portions("Psalms 119:174–end; 120") == {
        "119": [174, 175, 176],
        "120": list(range(1, len(corpus()["120"]) + 1)),
    }
    assert psalm_text("4, 91", gloria="each").count(GLORIA) == 2
    assert psalm_text("4, 91", gloria="end").count(GLORIA) == 1
    assert GLORIA not in psalm_text("Psalm (23)")


@pytest.mark.parametrize(
    "citation",
    [
        "Psalm 0",
        "Psalm 151",
        "Psalm 23:0-1",
        "Psalm 119:176-177",
        "Psalm 119:10-2",
        "Psalm 119:10-12,11",
        "Psalm 23, 200",
        "Psalm 23:1a",
        "John 1",
    ],
)
def test_invalid_ranges_never_return_partial_text(citation):
    result = resolve_passage(citation, "NEW_COVERDALE", "full", "owner")
    assert result.notice and not result.text


def test_psalter_destinations():
    for destination in ("owner", "preview", "share", "print", "pdf", "word", "offline"):
        text = resolve_passage("Psalm 23:1", "NEW_COVERDALE", "full", destination).text
        assert "therefore I can lack nothing" in text and "green pastures" not in text
        assert not resolve_passage(
            "Psalm 23", "NEW_COVERDALE", "reference", destination
        ).text
    for destination in ("history", "search", "pco", "reference"):
        assert not resolve_passage(
            "Psalm 23", "NEW_COVERDALE", "full", destination
        ).text


def test_psalm_override_only_saves_settings(app, auth_client, service_factory):
    client, owner = auth_client
    service_factory(owner, 401, service_date="2027-03-07")
    patch = dict(
        lesson_key="psalm",
        lesson_mode="custom",
        custom_passage="Psalm 23:1",
        source="NEW_COVERDALE",
        display="full",
        portion="long",
    )

    def save(**changes):
        return client.post(
            "/service/401/lesson-passage",
            data=dict(patch, **changes),
            headers={"Accept": "application/json"},
        )

    assert save(custom_passage="Psalm 999").status_code == 400
    assert save(lesson_key="lesson_1").status_code == 400
    assert save().status_code == 200
    with app.app_context():
        raw = (
            get_db()
            .execute("select lesson_overrides from services where id=401")
            .fetchone()[0]
        )
        assert json.loads(raw)["_readings"]["psalm"]["display"] == "full"
        assert "shepherd" not in raw
    view = client.get("/service/401/view").text
    assert "therefore I can lack nothing" in view


def test_reject_reordering_and_other_numbering():
    with pytest.raises(ValueError, match="together"):
        portions("23:1; 24; 23:2")
    for ref in ("33:1–8,18–22", "71:17–24"):
        with pytest.raises(ValueError, match="custom range"):
            portions(ref)


def test_psalm_in_downloads(auth_client, service_factory):
    import io
    from docx import Document

    client, owner = auth_client
    service_factory(
        owner,
        402,
        service_date="2027-03-07",
        lesson_overrides={
            "psalm": "Psalm 23:1",
            "_readings": {
                "psalm": {
                    "citation": "Psalm 23:1",
                    "source": "NEW_COVERDALE",
                    "mode": "custom",
                    "display": "full",
                    "portion": "long",
                }
            },
        },
    )
    from test_service_review import approval

    def download(extension):
        result = client.get(f"/service/402/export.{extension}")
        if result.status_code == 302:
            client.post(result.location, data=approval(client.get(result.location)))
            return client.get(f"/service/402/export.{extension}")
        return result

    word = download("docx")
    assert word.data.startswith(b"PK"), word.status_code
    doc = Document(io.BytesIO(word.data))
    assert "therefore I can lack nothing" in "\n".join(p.text for p in doc.paragraphs)
    assert download("pdf").data.startswith(b"%PDF")
