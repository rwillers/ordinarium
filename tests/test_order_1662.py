"""Exercise the actual preview, atomic write, recovery and parish boundary."""

import json

from ordinarium.db import get_database_gateway
from ordinarium.order_1662 import AST, EXCLUDED, HISTORIC
from ordinarium.placements import OPENING, EXHORTATION
from ordinarium.service_store import load_service_payload
from ordinarium.text_overrides import upsert_user_text_override
from team_helpers import shared, member
from test_team_discussion import sign

SID = 6162


def preview(client, revision=0, sid=SID, **changes):
    return client.post(
        f"/service/{sid}/order-preview",
        json={"preset": "1662", "revision": revision, **changes},
    )


def apply(client, response, revision=0, sid=SID, **changes):
    params = {k: response.json[k] for k in ("preset", "stamp", "ending")}
    return client.post(
        f"/service/{sid}/order-apply",
        headers={"X-Service-Revision": str(revision)},
        json={**params, "revision": revision, **changes},
    )


def saved(app, owner):
    with app.app_context():
        return load_service_payload(get_database_gateway(), SID, owner)


def test_apply_again_switch_and_undo(app, auth_client, service_factory):
    client, owner = auth_client
    original = {
        "law.form": "summary",
        "creed.form": "apostles",
        "lords_prayer.form": "traditional",
    }
    service_factory(
        owner,
        SID,
        rite=AST,
        service_date="2027-06-27",
        service_option_values=original,
        text_disabled=json.dumps(["text:1278"]),
    )
    first = preview(client, ending="remainder")
    assert first.status_code == 200
    assert first.json["rows"][0]["change"] == "Added"
    assert saved(app, owner)["revision"] == 0
    assert apply(client, first, ending="standard").status_code == 409
    assert apply(client, first).status_code == 200
    plan = saved(app, owner)
    assert json.loads(plan["text_order"]) == list(HISTORIC + EXCLUDED)
    assert json.loads(plan["text_disabled"]) == list(EXCLUDED)
    assert plan["service_option_values"] == {
        **original,
        "order1662.ending": "remainder",
        "law.form": "decalogue",
        "creed.form": "nicene",
    }
    assert apply(client, first).status_code == 409
    again = preview(client, 1)
    assert again.json["changed"] is False
    assert apply(client, again, 1).status_code == 200
    assert saved(app, owner)["revision"] == 1
    back = preview(client, 1, preset="penitential")
    assert apply(client, back, 1).status_code == 200
    restored = saved(app, owner)
    assert restored["service_option_values"] == original
    assert json.loads(restored["text_disabled"]) == ["text:1278"]
    assert EXHORTATION not in restored["text_order"]
    assert (
        client.post(
            f"/service/{SID}/history", data=dict(revision=2, action="undo")
        ).status_code
        == 302
    )
    recovered = saved(app, owner)
    assert recovered["text_order"] == plan["text_order"]
    assert recovered["service_option_values"] == plan["service_option_values"]


def test_custom_and_seasonal_omissions(app, auth_client, service_factory):
    client, owner = auth_client
    service_factory(
        owner,
        SID,
        rite=AST,
        service_date="2027-03-07",
        text_order=json.dumps(["text:1273", "text:1278", "custom:601", "text:1274"]),
        text_disabled=json.dumps(["custom:601"]),
    )
    with app.app_context():
        get_database_gateway().execute(
            "insert into service_custom_elements(id,service_id,user_id,title,text) values (601,?,?,?,?)",
            (SID, owner, "Announcements", "Do not send in preview"),
        )
    first = preview(client)
    assert "Do not send in preview" not in first.text
    assert apply(client, first).status_code == 200
    plan = saved(app, owner)
    order = json.loads(plan["text_order"])
    assert order[order.index("text:1273") + 1] == "custom:601"
    assert set(json.loads(plan["text_disabled"])) == set(EXCLUDED) | {
        "custom:601",
        "text:1267",
    }


def test_no_split_of_local_text(app, auth_client, service_factory):
    client, owner = auth_client
    service_factory(owner, SID, rite=AST, service_date="2027-06-27")
    old = preview(client)
    with app.app_context():
        upsert_user_text_override(owner, 1283, "Parish prayer")
    assert apply(client, old).status_code == 409
    conflict = preview(client)
    assert conflict.json["blockers"] and "Parish prayer" not in conflict.text
    assert apply(client, conflict).status_code == 409
    assert saved(app, owner)["revision"] == 0


def test_rite_and_grants(app, auth_client, user_factory, service_factory):
    client, owner = auth_client
    service_factory(owner, SID, service_date="2027-06-27")
    assert preview(client).status_code == 404
    parish = shared(app, owner)
    viewer = user_factory(email="viewer@example.org")
    member(app, parish, viewer, "viewer")
    with app.app_context():
        get_database_gateway().execute(
            "update services set rite=? where id=911", (AST,)
        )
    proposal = preview(client, sid=911)
    assert proposal.status_code == 200
    sign(client, viewer)
    assert preview(client, sid=911).status_code == 404
    assert apply(client, proposal, sid=911).status_code == 404
    sign(client, owner)
    assert apply(client, proposal, sid=911).status_code == 200


def test_cross_rite_replacement_cannot_bypass_review(app, auth_client, service_factory):
    client, owner = auth_client
    service_factory(
        owner,
        SID,
        rite=AST,
        service_date="2027-06-27",
        service_option_values={
            "post_communion.form": "other_rite",
            "prayers.form": "rat",
        },
    )
    with app.app_context():
        upsert_user_text_override(owner, 94, "Parish post communion")
    assert preview(client).json["blockers"]
    assert not preview(client, ending="remainder").json["blockers"]
    with app.app_context():
        upsert_user_text_override(owner, 81, "Our parish intercessions")
    assert len(preview(client).json["blockers"]) == 2


def test_switch_back_restores_gloria_and_lent_reminder(
    app, auth_client, service_factory
):
    client, owner = auth_client
    service_factory(owner, SID, rite=AST, service_date="2027-02-14")
    result = preview(client)
    assert any("Exhortation" in note for note in result.json["notes"])
    assert apply(client, result).status_code == 200
    assert "text:1267" in saved(app, owner)["text_disabled"]
    assert apply(client, preview(client, 1, preset="default"), 1).status_code == 200
    assert "text:1267" not in saved(app, owner)["text_disabled"]


def test_selective_order_copy_round_trip(app, auth_client, service_factory):
    from ordinarium.service_copy import (
        configuration_statements,
        load_service_copy_source,
    )

    client, owner = auth_client
    service_factory(
        owner,
        SID,
        rite=AST,
        service_date="2027-06-27",
        service_option_values={"creed.form": "apostles"},
    )
    service_factory(owner, 6163, rite=AST, service_date="2027-06-27")
    service_factory(owner, 6164, rite=AST, service_date="2027-06-27")
    assert apply(client, preview(client, sid=6163), sid=6163).status_code == 200
    with app.app_context():
        db = get_database_gateway()

        def copy(source_id):
            source = load_service_copy_source(db, source_id, owner)
            target = load_service_payload(db, SID, owner)
            db.batch(
                configuration_statements(db, owner, source, SID, target, ["order"])
            )
            return load_service_payload(db, SID, owner)

        historic = copy(6163)
        assert set(json.loads(historic["text_disabled"])) == set(EXCLUDED)
        assert historic["service_option_values"] == {
            "law.form": "decalogue",
            "creed.form": "nicene",
        }
        reverted = copy(6164)
        assert not json.loads(reverted["text_disabled"])
        assert reverted["service_option_values"] == {"creed.form": "apostles"}
