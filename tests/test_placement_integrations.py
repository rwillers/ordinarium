"""The shared source must never merge publication links or team discussions."""

import json
from uuid import uuid4

from ordinarium.db import get_database_gateway
from ordinarium.pco_sync import build_pco_item_payloads, publication_plan
from ordinarium.team_services import occurrences
from ordinarium.review_findings import _omission_labels
from team_helpers import shared
from test_placements import OPENING, PRAYER, AST


def test_parish_discussions_and_omission(app, auth_client):
    client, owner = auth_client
    shared(app, owner)
    with app.test_request_context():
        db = get_database_gateway()
        db.execute(
            "update services set rite=?, text_order=? where id=911",
            (AST, json.dumps([OPENING, PRAYER])),
        )
        service = db.fetch_one("select * from services where id=911")
        opening, later = occurrences(service)[:2]
        assert opening["title"] == later["title"] + " · Opening"
        assert _omission_labels(service, [OPENING]) == {OPENING: opening["title"]}
    url = "/service/911/discussion?section="
    comment = dict(
        action="comment", revision=0, request_id=uuid4().hex, body="Opening only"
    )
    assert client.post(url + OPENING, data=comment).status_code == 303
    assert "Opening only" in client.get(url + OPENING).text
    assert "Opening only" not in client.get(url + PRAYER).text


def test_additional_placement_preserves_existing_remote_link(app):
    with app.app_context():
        payloads = build_pco_item_payloads(
            [
                dict(
                    token=OPENING,
                    title="Prayer",
                    detailed_title="Prayer · Opening",
                    text="Shared",
                ),
                dict(token=PRAYER, title="Prayer", text="Shared"),
            ]
        )
    remote = []
    links = []
    for payload, identifier in zip(reversed(payloads), ("original", "new")):
        remote.append(
            dict(id=identifier, attributes=payload["payload"]["data"]["attributes"])
        )
        links.append(
            dict(
                pco_item_id=identifier,
                ordinarium_token=payload["token"],
                last_content_hash=payload["content_hash"],
            )
        )
        result = publication_plan(911, remote, links, payloads)
        assert result["changes"][1][1] == "original"
        assert not result["removed_links"]
        assert result["review"]["groups"]["Add to plan"] == (
            ["Prayer · Opening"] if len(links) == 1 else []
        )
    assert result["changes"][0][1] == "new"


def test_copy_keeps_only_applicable_prayer_forms(app, auth_client, service_factory):
    from ordinarium.service_copy import (
        create_service_from_copy,
        load_service_copy_source,
    )

    _, owner = auth_client
    key = "lords_prayer.opening_form"
    common = {"lords_prayer.form": "traditional"}
    both = {**common, key: "contemporary"}
    service_factory(
        owner,
        966,
        rite=AST,
        text_order=json.dumps([OPENING, PRAYER]),
        service_option_values=both,
    )
    with app.app_context():
        db = get_database_gateway()
        source = load_service_copy_source(db, 966, owner)

        def copied(fields, initial):
            sid = create_service_from_copy(db, owner, source, initial, fields)
            return load_service_copy_source(db, sid, owner)["service_option_values"]

        assert copied(["service_option_values"], {}) == common
        assert copied(["order", "service_option_values"], {}) == both
        source["order_tokens"] = [PRAYER]
        assert copied(["order"], {"service_option_values": both}) == common
        assert source["service_option_values"] == both
