from datetime import date, timedelta
import hashlib
import json

import pytest

from ordinarium.db import get_gateway_connection
from ordinarium import pco_plan_operations, pco_sync


def test_plan_operation_lease_outlives_worker_and_provider_deadlines():
    assert pco_plan_operations.PLAN_OPERATION_LEASE_SECONDS >= 180


def test_plan_operation_reconciles_provider_success_before_d1_write(
    app, user_factory, service_factory, monkeypatch
):
    user_id = user_factory(email="plan-reconcile@example.com")
    service_id = service_factory(
        user_id=user_id,
        service_id=911,
        service_date=(date.today() + timedelta(days=3)).isoformat(),
    )
    remote_plans = []
    creates = []
    monkeypatch.setattr(
        pco_plan_operations,
        "list_plans_by_title",
        lambda *_args: list(remote_plans),
    )
    monkeypatch.setattr(pco_plan_operations, "list_plan_times", lambda *_args: [])
    monkeypatch.setattr(
        pco_plan_operations, "create_plan_time", lambda *_args: {"data": {"id": "t1"}}
    )
    monkeypatch.setattr(
        pco_plan_operations, "import_plan_template", lambda *_args: None
    )

    def create(*_args):
        creates.append("create")
        remote = {"id": "remote-plan-1", "attributes": {"title": "Sunday"}}
        remote_plans.append(remote)
        return {"data": remote}

    monkeypatch.setattr(pco_plan_operations, "create_plan", create)
    original_advance = pco_plan_operations._advance_operation
    interrupted = False

    def advance(*args, **kwargs):
        nonlocal interrupted
        if args[3] == "plan_created" and not interrupted:
            interrupted = True
            raise RuntimeError("simulated D1 interruption")
        return original_advance(*args, **kwargs)

    monkeypatch.setattr(pco_plan_operations, "_advance_operation", advance)
    values = {
        "service_type_id": "type-1",
        "service_type_name": "Sunday",
        "plan_title": "Sunday",
        "plan_date": (date.today() + timedelta(days=3)).isoformat(),
        "plan_time": "10:00",
        "timezone_offset": "0",
        "template_id": None,
        "series_title": None,
    }
    with app.app_context():
        db = get_gateway_connection()
        with pytest.raises(RuntimeError, match="simulated D1 interruption"):
            pco_plan_operations.complete_pco_plan_operation(
                db=db,
                user_id=user_id,
                service_id=service_id,
                access_token="token",
                base_url="base",
                values=values,
            )
        plan_id, _title, _operation_id = (
            pco_plan_operations.complete_pco_plan_operation(
                db=db,
                user_id=user_id,
                service_id=service_id,
                access_token="token",
                base_url="base",
                values=values,
            )
        )

    assert plan_id == "remote-plan-1"
    assert creates == ["create"]


def test_item_marker_reconciles_provider_success_before_link_write(
    app, user_factory, service_factory, monkeypatch
):
    user_id = user_factory(email="item-reconcile@example.com")
    service_id = service_factory(user_id=user_id, service_id=912)
    remote_items = []
    creates = []
    with app.app_context():
        payloads = pco_sync.build_pco_item_payloads(
            [{"token": "text:collect", "title": "Collect", "text": "Text"}]
        )
    monkeypatch.setattr(pco_sync, "list_plan_items", lambda *_args: list(remote_items))

    def create(*args):
        creates.append("create")
        remote_items.append(
            {"id": "item-1", "attributes": args[4]["data"]["attributes"]}
        )
        return {"data": {"id": "item-1"}}

    monkeypatch.setattr(pco_sync, "create_plan_item", create)
    original_upsert = pco_sync.upsert_service_pco_item_link
    interrupted = False

    def upsert(*args, **kwargs):
        nonlocal interrupted
        if not interrupted:
            interrupted = True
            raise RuntimeError("simulated D1 interruption")
        return original_upsert(*args, **kwargs)

    monkeypatch.setattr(pco_sync, "upsert_service_pco_item_link", upsert)
    with app.app_context():
        with pytest.raises(RuntimeError, match="simulated D1 interruption"):
            pco_sync._sync_pco_item_delta(
                service_id, "base", "token", "type-1", "plan-1", payloads
            )
        pco_sync._sync_pco_item_delta(
            service_id, "base", "token", "type-1", "plan-1", payloads
        )
        links = pco_sync.list_service_pco_item_links(service_id)

    assert creates == ["create"]
    assert links[0]["pco_item_id"] == "item-1"


@pytest.mark.parametrize(
    "status,step,expected",
    [("completed", "completed", "new"), ("retry", "plan_created", "old")],
)
def test_only_unfinished_legacy_setups_resume(
    app, user_factory, service_factory, monkeypatch, status, step, expected
):
    owner = user_factory()
    service_id = service_factory(user_id=owner, service_id=913)
    values = dict(
        service_type_id="type",
        service_type_name="Sunday",
        plan_title="Easter",
        plan_date="2099-04-12",
        plan_time="10:00",
        timezone_offset="0",
        template_id=None,
        series_title=None,
    )
    legacy_key = hashlib.sha256(
        json.dumps(
            dict(user_id=owner, service_id=service_id, **values),
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()
    monkeypatch.setattr(
        pco_plan_operations, "list_plans_by_title", lambda *_: [{"id": "old"}]
    )
    monkeypatch.setattr(pco_plan_operations, "list_plan_times", lambda *_: [])
    monkeypatch.setattr(pco_plan_operations, "create_plan_time", lambda *_: {})
    monkeypatch.setattr(
        pco_plan_operations, "create_plan", lambda *_: {"data": {"id": "new"}}
    )
    with app.app_context():
        db = get_gateway_connection()
        db.execute(
            """insert into pco_plan_operations(id, operation_key,user_id,service_id,mode,pco_service_type_id,pco_plan_id,status,step)
                      values ('old-op',?,?,?,'create_new','type','old',?,?)""",
            (legacy_key, owner, service_id, status, step),
        )
        plan_id, _, _ = pco_plan_operations.complete_pco_plan_operation(
            db=db,
            user_id=owner,
            service_id=service_id,
            access_token="token",
            base_url="base",
            values=values,
        )
        assert plan_id == expected


@pytest.mark.parametrize("post_status", [503, 429])
def test_creation_outcome_survives_failed_reconciliation_reads(
    app, user_factory, service_factory, monkeypatch, post_status
):
    owner = user_factory()
    service_id = service_factory(user_id=owner, service_id=914)
    creates = []
    visible = []
    reads = []

    def create(*args):
        creates.append("create")
        if len(creates) == 1:
            raise pco_plan_operations.PcoApiError(
                "temporarily unavailable", status_code=post_status
            )
        return {"data": {"id": "second"}}

    def list_plans(*args):
        reads.append("read")
        if len(reads) == 2:
            raise pco_plan_operations.PcoApiError("rate limited", status_code=429)
        return list(visible)

    monkeypatch.setattr(pco_plan_operations, "list_plans_by_title", list_plans)
    monkeypatch.setattr(pco_plan_operations, "create_plan", create)
    monkeypatch.setattr(pco_plan_operations, "list_plan_times", lambda *_: [])
    monkeypatch.setattr(pco_plan_operations, "create_plan_time", lambda *_: {})
    with app.app_context():

        def submit():
            return pco_plan_operations.complete_pco_plan_operation(
                db=get_gateway_connection(),
                user_id=owner,
                service_id=service_id,
                access_token="token",
                base_url="base",
                values=dict(
                    service_type_id="type",
                    plan_title="Sunday",
                    plan_date="2099-01-04",
                    plan_time="10:00",
                    timezone_offset="0",
                ),
            )

        with pytest.raises(pco_sync.PcoSyncError, match="Check Planning Center"):
            submit()
        with pytest.raises(pco_sync.PcoSyncError, match="rate limited"):
            submit()
        if post_status == 503:
            with pytest.raises(pco_sync.PcoSyncError, match="uncertain result"):
                submit()
            visible.append({"id": "first"})
            assert submit()[0] == "first"
            assert len(creates) == 1
        else:
            visible.append({"id": "someone-else"})
            with pytest.raises(pco_sync.PcoSyncError, match="manual resolution"):
                submit()
            assert len(creates) == 1
            visible.clear()
            assert submit()[0] == "second"
            assert len(creates) == 2
