import pytest

from ordinarium.plan_items import build_plan_items
from ordinarium.placements import RITES, role_for
from ordinarium.db import get_database_gateway

AST = "Anglican Standard Text"
RAT = "Renewed Ancient Text"
OPENING = "text:1283:opening"
PRAYER = "text:1283"


def test_registry_matches_catalog(app):
    with app.app_context():
        for name, rite in RITES.items():
            rows = build_plan_items(0, name, [], [], custom_rows=[])
            assert list(rite.roles) == [row["token"] for row in rows]
            assert len(set(rite.roles.values())) == len(rows)
    assert role_for(OPENING) == role_for(PRAYER) == "lords_prayer"


def test_explicit_placement_only(app):
    with app.app_context():
        rows = build_plan_items(0, AST, [OPENING, PRAYER], [PRAYER], custom_rows=[])
        assert [r["token"] for r in rows[:2]] == [OPENING, PRAYER]
        assert rows[0]["text"] == rows[1]["text"]
        assert not rows[0]["disabled"] and rows[1]["disabled"]
        assert len(rows) == 30
        assert rows[0]["placement_label"].endswith(" · Opening")
        assert len(build_plan_items(0, RAT, [OPENING], [], custom_rows=[])) == 29


@pytest.mark.parametrize(
    "rite,order,disabled",
    [
        (AST, [PRAYER, PRAYER], []),
        (AST, [OPENING, OPENING], []),
        (AST, ["text:1283:invented"], []),
        (RAT, [OPENING], []),
        (AST, ["text:89"], []),
        (AST, ["text:99999"], []),
        (AST, [PRAYER], [OPENING]),
    ],
)
def test_invalid_placement_does_not_mutate(
    app, auth_client, service_factory, rite, order, disabled
):
    client, owner = auth_client
    service_factory(owner, 660, rite=rite, service_date="2027-02-07")
    response = client.patch(
        "/service/660",
        data=dict(autosave="1", ids=",".join(order), disabled=",".join(disabled)),
    )
    assert response.status_code == 400 and not response.json["ok"]
    with app.app_context():
        assert (
            get_database_gateway().fetch_one(
                "select revision from services where id=660"
            )["revision"]
            == 0
        )
