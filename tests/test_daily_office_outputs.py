"""Exercise the same approved appointments from creation through distribution."""

from datetime import date
from io import BytesIO
from docx import Document
import pytest

from ordinarium.offices import OFFICES, COMPLINE, readings, preview_choices
from ordinarium.office_plan import groups
from ordinarium.service_option_registry import get_service_option_definitions_for_rite
from ordinarium.editions import resolve_edition, frozen_payload
from ordinarium.pco_sync import _load_service_plan


@pytest.mark.parametrize("rite", OFFICES)
def test_office_outputs(app, auth_client, service_factory, rite):
    client, owner = auth_client
    service_factory(owner, 830, rite=rite, service_date="2027-03-09")
    path = "/service/830"
    with app.app_context():
        definitions = get_service_option_definitions_for_rite(rite)
        assert {k for _, keys in groups(definitions) for k in keys} == set(definitions)
        refs = readings(rite, date(2027, 3, 9), {})
        if rite == COMPLINE:
            assert set(refs) == {"lesson_1", "psalm"}
            assert "office.lessons" not in definitions
        fixed = frozen_payload(resolve_edition(830, owner, "share"))
        _, items = _load_service_plan(830, owner)
        psalm = next(i for i in items if i.get("office_role") == "psalm")
        assert "New Coverdale" in psalm["text"] and len(psalm["text"]) < 130
        assert any(refs["lesson_1"] in i["text"] for i in items)
        for audience in ("reader", "bulletin", "order", "musician", "celebrant"):
            edition = resolve_edition(830, owner, "word", audience=audience)
            assert not edition["blocked"] and edition["context"]["ordinaries"]
    data = client.post(path + "/offline").json
    if not data.get("html"):
        data = client.post(path + "/offline", data=dict(stamp=data["stamp"])).json
    assert rite in data["html"] and "New Coverdale" in data["html"]
    assert "esv-preview" not in data["html"]
    word = client.get(path + "/export.docx")
    assert word.status_code == 200
    text = "\n".join(p.text for p in Document(BytesIO(word.data)).paragraphs)
    assert "New Coverdale" in text and refs["lesson_1"] in text
    assert client.get(path + "/export.pdf").data.startswith(b"%PDF")
    assert client.post(
        path + "/service-options",
        json={"option_values": {"office.psalm_selection": "23:1"}},
    ).json["ok"]
    assert "therefore I can lack nothing" in client.get(path + "/view").text
    assert "therefore I can lack nothing" not in str(fixed)


def test_compline_preview_never_uses_custom_text(app):
    with app.app_context():
        day = date(2027, 3, 9)
        assert preview_choices(COMPLINE, day, {"office.first": "John 3:16"}, None) == {}
        assert (
            preview_choices(COMPLINE, day, {}, None)["lesson_1"][0]["long"]
            == "Jeremiah 14:9"
        )


def test_search_and_comparison_keep_psalm_references(app, auth_client, service_factory):
    from ordinarium.text_library import _choices
    from ordinarium.text_rendering import build_rendered_ordinaries
    from ordinarium.service_store import load_service_for_text

    _, owner = auth_client
    service_factory(
        owner,
        835,
        rite=COMPLINE,
        service_date="2027-03-09",
        service_option_values={"office.psalm_selection": "23:1"},
    )
    with app.test_request_context():
        service, data = load_service_for_text(835, owner)
        for destination in ("history", "comparison", "search", "pco"):
            rows = build_rendered_ordinaries(
                835,
                service,
                data,
                owner,
                reading_destination=destination,
                document_details=True,
            )
            psalm = next(r for r in rows if r.get("office_role") == "psalm")
            assert "therefore I can lack nothing" not in psalm["text"]
            assert not psalm["document_reading"]["full"]
        candidates = list(_choices(owner, dict(service, id=835), {}))
        assert any(
            c["kind"] == "reading" and c["value"] == "Psalm 23:1" for c in candidates
        )
        assert "therefore I can lack nothing" not in str(candidates)


@pytest.mark.parametrize("rite", OFFICES)
def test_office_musician_receives_invitatory_and_canticles(
    app, auth_client, service_factory, rite
):
    _, owner = auth_client
    service_factory(owner, 838, service_date="2027-03-09", rite=rite)
    with app.app_context():
        for destination in ("share", "pdf", "word"):
            edition = resolve_edition(838, owner, destination, audience="musician")
            music = {
                row["office_role"]: row["text"].split("**Next ·")[0]
                for row in edition["context"]["ordinaries"]
            }
            assert (
                "open our lips" in music["invitatory"]
                if rite != COMPLINE
                else "Glory" in music["invitatory"]
            )
            if rite == COMPLINE:
                assert "Guide us waking" in music["nunc_dimittis"]
            else:
                for role in ("canticle_1", "canticle_2"):
                    assert len(music[role]) > 200
