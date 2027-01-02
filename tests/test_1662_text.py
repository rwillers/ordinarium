"""BCP 2019 pp. 116, 142–143 and 147–148. No provider calls."""

import json

from ordinarium.db import get_database_gateway
from ordinarium.editions import frozen_payload, resolve_edition
from ordinarium.order1662_text import EXHORTATION as WORDING
from ordinarium.pco_sync import build_pco_item_payloads
from ordinarium.placements import EXHORTATION, OPENING
from ordinarium.text_export import format_document
from ordinarium.text_overrides import upsert_user_text_override

ORDER = [
    OPENING,
    "text:1263",
    "text:1264",
    "text:1268",
    "text:1269",
    "text:1270",
    "text:1271",
    "text:1272",
    "text:1274",
    "text:1273",
    "text:1279",
    "text:1275",
    EXHORTATION,
    "text:1276",
    "text:1277",
    "text:1280",
    "text:1281",
    "text:1285",
    "text:1282",
    "text:1287",
    "text:1283",
    "text:1288",
    "text:1267",
    "text:1289",
]
DISABLED = [f"text:{key}" for key in (1262, 1265, 1266, 1278, 1284, 1286, 1290)]


def service(factory, owner, sid, options=None, omitted=()):
    factory(
        owner,
        sid,
        rite="Anglican Standard Text",
        service_date="2027-03-07",
        text_order=json.dumps(ORDER),
        text_disabled=json.dumps(DISABLED + list(omitted)),
        service_option_values={
            "law.form": "decalogue",
            "lords_prayer.form": "traditional",
            **(options or {}),
        },
    )


def items(edition):
    return {row["token"]: row for row in edition["context"]["ordinaries"]}


def test_standard_ending_and_placements(app, auth_client, service_factory):
    client, owner = auth_client
    service(service_factory, owner, 1662)
    with app.app_context():
        edition = resolve_edition(1662, owner)
        rows = items(edition)
        assert list(rows) == ORDER
        assert rows["text:1264"]["title"] == "The Decalogue"
        assert rows[EXHORTATION]["title"] == "The Exhortation"
        assert rows[EXHORTATION]["text"] == WORDING
        assert len(WORDING.split("\n\n")) == 6
        assert "Exhortation" not in rows["text:1275"]["text"]
        assert "And now as our Savior" not in rows[OPENING]["text"]
        assert "And now as our Savior" in rows["text:1283"]["text"]
        assert "Our Father, who art" in rows[OPENING]["text"]
        first = rows["text:1282"]["text"]
        assert "bread and wine" in first and "may break the bread" in first
        assert first.endswith("in remembrance of me.”")
        assert "‡" not in first and "†" not in first
        assert "Therefore, O Lord and heavenly Father" not in first
        assert "Almighty and everliving God" in rows["text:1288"]["text"]
        payloads = build_pco_item_payloads(list(rows.values()))
        assert [p["token"] for p in payloads] == ORDER
        assert (
            payloads[ORDER.index(EXHORTATION)]["payload"]["data"]["attributes"]["title"]
            == "The Exhortation"
        )
        document = format_document(edition["context"], 1662)
        headings = [
            r["title_markdown"] for r in document["ordinaries"] if r["show_title"]
        ]
        assert headings.count("The Lord’s Prayer") == 2
        assert headings.count("The Exhortation") == 1
    plan = client.get("/service/1662").text
    assert "The Decalogue" in plan and "Dearly beloved in the Lord" in plan
    service(service_factory, owner, 1665, {"order1662.ending": "remainder"})
    preview = client.post(
        "/service/1665/service-option-preview",
        json={
            "row_token": "text:1288",
            "option_values": {},
        },
    )
    assert preview.status_code == 200
    assert "Therefore, O Lord and heavenly Father" in preview.json["preview_html"]
    assert "Almighty and everliving God" not in preview.json["preview_html"]


def test_remainder_and_named_recovery(app, auth_client, service_factory):
    client, owner = auth_client
    service(
        service_factory,
        owner,
        1663,
        {
            "order1662.ending": "remainder",
            "consecration.memorial_form": "alternate_acclamation",
            "post_communion.form": "other_rite",
            "prayers.form": "rat",
        },
        omitted=[EXHORTATION],
    )
    assert (
        client.post(
            "/service/1663/history",
            data={"action": "name", "label": "Before", "revision": 0},
        ).status_code
        == 302
    )
    with app.app_context():
        db = get_database_gateway()
        version = db.fetch_one(
            "select id from service_history where service_id=1663 and kind='named'"
        )["id"]
        db.execute(
            "update services set text_order=null, text_disabled=null,service_option_values='{}' where id=1663"
        )
        old = resolve_edition(1663, owner, version=version)
        rows = items(frozen_payload(old))
        assert (
            EXHORTATION not in rows and "Exhortation" not in rows["text:1275"]["text"]
        )
        assert "mystery of faith" not in rows["text:1282"]["text"]
        second = rows["text:1288"]["text"]
        assert "mystery of faith" in second and "By him, and with him" in second
        assert "Almighty and everliving God" not in second
        ordinary = items(resolve_edition(1663, owner))
        assert OPENING not in ordinary and EXHORTATION not in ordinary
        assert "By him, and with him" in ordinary["text:1282"]["text"]


def test_later_house_replacement_stays_private(app, auth_client, service_factory):
    _, owner = auth_client
    service(service_factory, owner, 1664, {"order1662.ending": "remainder"})
    with app.app_context():
        for key in (1275, 1282, 1283, 1288):
            upsert_user_text_override(owner, key, "Private local text ‡ second part")
        edition = resolve_edition(1664, owner)
        assert edition["blocked"]
        rows = items(edition)
        assert (
            rows[EXHORTATION]["text"] == WORDING
            and not rows[EXHORTATION]["house_use_applied"]
        )
        assert "Private local text" not in json.dumps(frozen_payload(edition))
        for token in ("text:1275", "text:1282", OPENING, "text:1283", "text:1288"):
            assert "compatible wording" in rows[token]["text"]


def test_comparison_and_team_use_resolved_forms(app, auth_client, service_factory):
    from ordinarium.team_services import occurrences

    client, owner = auth_client
    service(service_factory, owner, 1666)
    service(
        service_factory,
        owner,
        1667,
        {"order1662.ending": "remainder", "law.form": "summary"},
    )

    def team_title(sid):
        with app.test_request_context():
            saved = get_database_gateway().fetch_one(
                "select * from services where id=?", (sid,)
            )
            return next(
                r["title"] for r in occurrences(saved) if r["token"] == "text:1264"
            )

    assert team_title(1666) == "The Decalogue"
    assert team_title(1667) == "The Summary of the Law"
    comparison = client.get("/services/compare?service_id=1666&against=service:1667")
    assert comparison.status_code == 200
    assert "The Decalogue" in comparison.text
    assert "The Post Communion Prayer" in comparison.text
    assert "Conclusion of the Prayer of Consecration" in comparison.text
    assert "Therefore" in comparison.text
    response = client.post(
        "/service/1666/service-options", json={"option_values": {"law.form": "summary"}}
    )
    assert response.status_code == 200
    assert team_title(1666) == "The Summary of the Law"
    with app.app_context():
        assert (
            items(resolve_edition(1666, owner))["text:1264"]["title"]
            == "The Summary of the Law"
        )
