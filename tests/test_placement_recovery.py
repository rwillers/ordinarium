"""An optional placement survives copying independently of its stock source."""

import json

from ordinarium.db import get_database_gateway
from ordinarium.planning_defaults import parish_snapshot
from ordinarium.seasonal import apply_season
from ordinarium.service_copy import (
    REUSABLE,
    create_service_from_copy,
    load_service_copy_source,
)
from ordinarium.team_music import music_items
from team_helpers import shared

RITE = "Anglican Standard Text"
OPENING = "text:1283:opening"
PRAYER = "text:1283"


def test_personal_and_parish_placement_copy(app, auth_client, service_factory):
    client, owner = auth_client
    service_factory(
        owner,
        101,
        rite=RITE,
        text_order=json.dumps([OPENING, "custom:270", PRAYER]),
        text_disabled=json.dumps([OPENING]),
        service_option_values={"prayers.adversity.especially_names": "Private wording"},
    )
    with app.app_context():
        get_database_gateway().execute(
            """insert into service_custom_elements(id,service_id,user_id,title,text)
               values (270,101,?,'Greeting','Welcome')""",
            (owner,),
        )
    assert (
        client.post(
            "/services/templates", data=dict(source_id=101, name="Two prayers")
        ).status_code
        == 302
    )
    with app.app_context():
        db = get_database_gateway()
        personal = json.loads(
            db.fetch_one("select configuration from service_templates")["configuration"]
        )
        parish = parish_snapshot(personal, "template")
        assert "Private wording" not in json.dumps(parish)
        assert "custom:270" not in json.dumps(parish)
        for source in (personal, parish):
            sid = create_service_from_copy(db, owner, source, {}, REUSABLE)
            copy = load_service_copy_source(db, sid, owner)
            custom = copy["custom_rows"][0]["id"]
            assert custom != 270
            assert copy["order_tokens"] == [OPENING, f"custom:{custom}", PRAYER]
            assert copy["disabled_tokens"] == [OPENING]

        # Copying visibility alone must not hide a future opening placement.
        sid = create_service_from_copy(db, owner, parish, {}, ["enabled"])
        assert load_service_copy_source(db, sid, owner)["disabled_tokens"] == []
        personal["order_tokens"].append("text:1283:unregistered")
        personal["service"]["rite"] = "Renewed Ancient Text"
        foreign = parish_snapshot(personal, "template")
        assert OPENING not in foreign["order_tokens"] + foreign["disabled_tokens"]
        assert "unregistered" not in json.dumps(foreign)


def test_seasonal_placement_label_and_visibility():
    row = dict(
        payload=dict(rite=RITE, season="Lent"),
        meta=dict(template_id="base"),
        source=dict(order_tokens=[PRAYER], disabled_tokens=[]),
    )
    rule = dict(
        rite=RITE,
        season="Lent",
        key="lent",
        name="Lent",
        fields=["order", "enabled"],
        configuration=dict(order_tokens=[OPENING, PRAYER], disabled_tokens=[OPENING]),
    )
    apply_season(None, row, [rule], "lent", {PRAYER: "The Lord’s Prayer"})
    assert row["source"] == rule["configuration"]
    assert "Opening" in row["changes"][0][2]
    assert OPENING not in str(row["changes"])


def test_shared_placement_recovery_preserves_music(app, auth_client):
    client, owner = auth_client
    shared(app, owner)
    with app.app_context():
        get_database_gateway().execute(
            "update services set rite=?, text_order=?, text_disabled=? where id=911",
            (RITE, json.dumps([OPENING, PRAYER]), json.dumps([PRAYER])),
        )
    history = "/service/911/history"
    assert (
        client.post(
            "/team/services/911/music",
            data=dict(
                action="add",
                revision=0,
                title="Prelude",
                placement="before",
                section=OPENING,
            ),
        ).status_code
        == 302
    )
    assert (
        client.post(
            history, data=dict(revision=1, action="name", label="Opening")
        ).status_code
        == 302
    )
    assert (
        client.patch(
            "/service/911",
            data=dict(autosave=1, ids=f"{PRAYER},{OPENING}", disabled=OPENING),
            headers={"X-Service-Revision": "1"},
        ).status_code
        == 200
    )
    with app.app_context():
        named = get_database_gateway().fetch_one(
            "select id from service_history where kind='named'"
        )["id"]
    for rev, action, order in (
        (2, "undo", [OPENING, PRAYER]),
        (3, "redo", [PRAYER, OPENING]),
        (4, "restore", [OPENING, PRAYER]),
    ):
        assert (
            client.post(
                history, data=dict(revision=rev, action=action, version_id=named)
            ).status_code
            == 302
        )
        with app.app_context():
            service = load_service_copy_source(get_database_gateway(), 911, -911)
            assert service["order_tokens"] == order
            assert service["disabled_tokens"] == order[1:]
            assert [m["occurrence_key"] for m in music_items(911)] == [OPENING]
