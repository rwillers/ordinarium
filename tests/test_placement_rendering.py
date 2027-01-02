"""Repeated stock placements stay distinct in every destination."""

import json

from ordinarium.editions import resolve_edition, frozen_payload
from ordinarium.pco_sync import build_pco_item_payloads
from ordinarium.text_export import format_document
from ordinarium.text_overrides import upsert_user_text_override
from ordinarium.worship import prepare_reader

OPENING = "text:1283:opening"
PRAYER = "text:1283"
TITLE = "The Lord’s Prayer"
LABEL = TITLE + " · Opening"


def _create(service_factory, owner, sid, tokens):
    service_factory(
        owner,
        sid,
        rite="Anglican Standard Text",
        service_date="2027-03-07",
        text_order=json.dumps(tokens),
        service_option_values={"lords_prayer.form": "traditional"},
    )


def _prayers(rows):
    return [r for r in rows if r["token"] in (OPENING, PRAYER)]


def test_reader_publication_and_print_identify_both_prayers(
    app, auth_client, service_factory
):
    client, owner = auth_client
    _create(service_factory, owner, 861, [OPENING, PRAYER])
    with app.app_context():
        edition = resolve_edition(861, owner)
        context = edition["context"]
        rows = _prayers(context["ordinaries"])
        assert [r["token"] for r in rows] == [OPENING, PRAYER]
        assert rows[0]["text"] == rows[1]["text"]
        assert [r["title"] for r in rows] == [TITLE, TITLE]
        payloads = build_pco_item_payloads(rows)
        assert [p["token"] for p in payloads] == [OPENING, PRAYER]
        assert [p["payload"]["data"]["attributes"]["title"] for p in payloads] == [
            LABEL,
            TITLE,
        ]
        frozen = json.loads(json.dumps(frozen_payload(edition)))
        assert frozen["format"] == 1
        printed = format_document(frozen["context"], 861)
        assert [
            r["title_markdown"] for r in printed["ordinaries"] if r["show_title"]
        ].count(TITLE) == 2
        prepare_reader(context)
        assert [r["reader_title"] for r in rows] == [LABEL, TITLE]
        assert [r["reader_token"] for r in rows] == [OPENING + "#1", PRAYER + "#1"]
    view = client.get("/service/861/view").text
    assert f'data-reader-title="{LABEL}"' in view
    assert (
        sum(TITLE in heading.split("</h3>", 1)[0] for heading in view.split("<h3>")[1:])
        == 2
    )


def test_bulletin_chooses_independent_placements_and_excludes_local_wording(
    app, auth_client, service_factory
):
    _, owner = auth_client
    _create(service_factory, owner, 862, [OPENING, PRAYER])
    with app.app_context():

        def bulletin(selected=None):
            return resolve_edition(
                862, owner, "word", audience="bulletin", selected=selected
            )

        choices = _prayers(bulletin()["choices"])
        assert [(r["title"], r["checked"]) for r in choices] == [
            (LABEL, True),
            (TITLE, True),
        ]
        for token in (OPENING, PRAYER):
            rows = _prayers(bulletin([token])["context"]["ordinaries"])
            assert [r["token"] for r in rows] == [token]
        upsert_user_text_override(owner, 1283, "Private parish wording")
        local = bulletin()
        assert not _prayers(local["context"]["ordinaries"])
        assert "Private parish wording" not in json.dumps(frozen_payload(local))
        chosen = _prayers(bulletin([OPENING])["context"]["ordinaries"])
        assert [r["token"] for r in chosen] == [OPENING]
        assert "Private parish wording" in chosen[0]["text"]


def test_comparison_tracks_the_placement_separately(auth_client, service_factory):
    client, owner = auth_client
    _create(service_factory, owner, 863, [OPENING, PRAYER])
    _create(service_factory, owner, 864, [PRAYER])
    _create(service_factory, owner, 865, [PRAYER, OPENING])
    path = "/services/compare?service_id=863&against=service:"
    added = client.get(path + "864").text
    assert LABEL + " · Unmatched" in added and "Absent" in added
    assert TITLE + " · Unmatched" not in added
    moved = client.get(path + "865").text
    assert LABEL in moved and "Position" in moved and " · Unmatched" not in moved
