import json

from ordinarium.db import get_database_gateway
from ordinarium.infrastructure import DatabaseStatement as SQL
from ordinarium.pco_store import (
    upsert_service_pco_link,
    upsert_service_pco_item_link,
    update_service_pco_sync_status,
)
from ordinarium.pco_sync import _load_service_plan, build_pco_item_payloads
from ordinarium.reading_choices import available_choices
from ordinarium.review_exceptions import exceptions
from ordinarium.service_store import load_service_for_text
from ordinarium.service_history import checkpoint


def findings(owner, sid=202):
    service, data = load_service_for_text(sid, owner)
    return {i["key"]: i for i in exceptions(sid, owner, service, data, [])}


def test_appointments_and_acknowledgment_scope(app, auth_client, service_factory):
    _, owner = auth_client
    service_factory(
        owner,
        202,
        service_date="2024-12-01",
        observance_handle="AdventI",
        lesson_overrides={
            "lesson_1": "Zech 14:1–9",
            "psalm": "Ps 50:1-6",
            "gospel": "Jn 3:16",
        },
    )
    with app.app_context():
        issues = findings(owner)
        assert set(issues) == {"gospel"}
        assert "Jn 3:16" in issues["gospel"]["message"]
        assert issues["gospel"]["kind"] == "warning"
        db = get_database_gateway()
        db.execute(
            "update services set revision=revision+1,title='Evening' where id=202"
        )
        assert findings(owner) == issues
        db.execute(
            "update services set lesson_overrides=? where id=202",
            (json.dumps(dict(gospel="John 3:1")),),
        )
        assert (
            findings(owner)["gospel"]["fingerprint"] != issues["gospel"]["fingerprint"]
        )
        assert findings(owner + 1) == {}


def test_vigil_and_optional_alternates(app, auth_client, service_factory):
    _, owner = auth_client
    day = "2027-03-27"
    with app.app_context():
        choices = available_choices(day, "EasterEve")
        response = choices["psalm:1"][1]["long"]
        lesson = choices["lesson_1:1"][0]["long"]
    service_factory(
        owner,
        202,
        service_date=day,
        observance_handle="EasterEve",
        lesson_overrides={
            "lesson_1:1": lesson,
            "psalm:1": response,
            "vigil_psalm": "Psalm 114",
            "_readings": {"psalm:2": {"mode": "omit", "citation": ""}},
        },
    )
    with app.app_context():
        assert not findings(owner)


def test_retained_overrides_and_reselected_choices(app, auth_client, service_factory):
    _, owner = auth_client
    service_factory(
        owner, 202, service_date="2024-12-01", lesson_overrides={"gospel": "John 3:16"}
    )
    with app.app_context():
        db = get_database_gateway()
        db.execute(
            """update services set proper_overrides='{"collect_of_the_day":"11","proper_preface":"12"}',offertory_sentence_id=13 where id=202"""
        )
        db.batch(
            [
                *checkpoint(owner, 202, 0, "Before edit"),
                SQL(
                    "update services set service_date='2024-12-08',revision=1 where id=202"
                ),
            ]
        )
        prior = findings(owner)
        assert set(prior) == {
            "gospel",
            "collect_of_the_day",
            "proper_preface",
            "offertory_sentence",
        }
        assert all(
            "Sunday, December 1, 2024" in issue["message"] for issue in prior.values()
        )
        db.batch(
            [
                *checkpoint(owner, 202, 1, "Before edit"),
                SQL(
                    "update services set offertory_sentence_id=null,revision=2 where id=202"
                ),
            ]
        )
        db.batch(
            [
                *checkpoint(owner, 202, 2, "Before edit"),
                SQL(
                    "update services set offertory_sentence_id=13,revision=3 where id=202"
                ),
            ]
        )
        del prior["offertory_sentence"]
        assert findings(owner) == prior


def test_compare_actual_payload_and_position_without_network(
    app, auth_client, service_factory
):
    _, owner = auth_client
    service_factory(owner, 202, service_date="2027-03-07")
    with app.test_request_context():
        db = get_database_gateway()
        upsert_service_pco_link(202, "type", "plan")
        issue = findings(owner)["pco"]
        assert issue["kind"] == "info" and "hasn’t been published" in issue["message"]
        _, items = _load_service_plan(202, owner)
        for item in build_pco_item_payloads(items):
            upsert_service_pco_item_link(
                202,
                item["token"],
                str(item["position"]),
                item["content_hash"],
                item["position"],
            )
        update_service_pco_sync_status(202, "success")
        assert not findings(owner)
        db.execute(
            "update services set updated_at='2100-01-02',revision=1 where id=202"
        )
        assert not findings(owner)
        db.execute(
            "update service_pco_item_links set last_position=900 where service_id=202 and last_position=0"
        )
        reordered = findings(owner)["pco"]
        assert "unpublished" in reordered["message"]
        db.execute(
            "update service_pco_item_links set last_position=0,last_content_hash='changed' where service_id=202 and last_position=900"
        )
        assert findings(owner)["pco"]["fingerprint"] != reordered["fingerprint"]
        update_service_pco_sync_status(202, "failed")
        assert "failed" in findings(owner)["pco"]["message"]


def test_linked_but_never_published_without_items(
    app, auth_client, service_factory, monkeypatch
):
    _, owner = auth_client
    service_factory(owner, 202, service_date="2027-03-07")
    monkeypatch.setattr(
        "ordinarium.review_exceptions._load_service_plan",
        lambda sid, uid: ({"id": sid}, []),
    )
    with app.test_request_context():
        upsert_service_pco_link(202, "type", "plan")
        assert "hasn’t been published" in findings(owner)["pco"]["message"]
        update_service_pco_sync_status(202, "success")
        assert not findings(owner)
