import pytest
from ordinarium.db import get_db


@pytest.fixture
def plan(app, auth_client, service_factory, monkeypatch):
    client, owner = auth_client
    service_factory(owner, 501, service_date="2099-01-04")
    with app.app_context():
        db = get_db()
        db.execute(
            "update users set feature_flags=? where id=?", ('{"pco_sync":true}', owner)
        )
        db.execute(
            "insert into pco_connections(user_id,access_token) values (?,'token')",
            (owner,),
        )
        db.execute(
            "insert into service_pco_links(service_id,pco_service_type_id,pco_plan_id) values (501,'type','plan')"
        )
        db.commit()
    remote = [{"id": "abc", "attributes": {"title": "<Hymn>"}}]
    calls = []
    monkeypatch.setattr("ordinarium.pco_sync.list_plan_items", lambda *args: remote)
    monkeypatch.setattr(
        "ordinarium.service_pco_routes.sync_service_plan",
        lambda *args, **kwargs: calls.append(kwargs) or {},
    )
    return client, remote, calls


def test_review_requires_current_plan_and_confirmation(plan):
    client, remote, calls = plan
    path = "/service/501/pco/sync"
    form = {"pco_sync_mode": "reset"}
    html = client.post(path, data=form).get_data(as_text=True)
    assert "&lt;Hymn&gt;" in html

    def submit():
        return client.post(
            path, data=form, headers={"Accept": "application/json"}
        ).get_json()

    first = submit()
    assert first["preview"]["groups"]["Remove from plan"] == ["<Hymn>"]
    form["review_token"] = first["review_token"]
    assert submit()["changed"]
    form["confirm_removals"] = "yes"
    remote[0]["attributes"]["title"] = "Reading"
    latest = submit()
    assert latest["changed"]
    assert not calls
    form["review_token"] = latest["review_token"]
    assert submit()["sync_status"] == "success"
    assert len(calls) == 1 and calls[0]["sync_mode"] == "reset"
    assert calls[0]["reviewed"]["remote"] == remote


def test_batch_requires_confirmation_for_exact_request(plan, app):
    with app.app_context():
        db = get_db()
        db.execute(
            "insert into service_pco_item_links(service_id,ordinarium_token,pco_item_id) values (501,'custom:999','abc')"
        )
        db.commit()
    client, _, calls = plan
    path = "/services/pco/batch-sync"
    payload = {
        "rows": [{"service_id": 501, "mode": "sync_linked"}],
        "pco_plan_tz_offset": "0",
        "pco_plan_time": "10:00",
    }
    review = client.post(path, json=payload).get_json()
    assert review["destructive"]
    payload["review_token"] = review["review_token"]
    assert client.post(path, json=payload).status_code == 409
    payload.update(confirm_removals=True, pco_plan_time="11:00")
    assert client.post(path, json=payload).status_code == 409
    assert not calls


def test_remote_text_edit_requires_specific_confirmation(plan, app, monkeypatch):
    client, remote, calls = plan
    monkeypatch.setattr(
        "ordinarium.pco_sync._load_service_plan",
        lambda *_: (
            {"service_date": "2099-01-04", "revision": 0},
            [{"token": "text:1", "title": "Collect", "text": "Original"}],
        ),
    )
    with app.app_context():
        db = get_db()
        db.execute(
            "insert into service_pco_item_links(service_id,ordinarium_token,pco_item_id,last_content_hash) values (501,'text:1','abc','previous')"
        )
        db.commit()
    remote[0]["attributes"] = {"title": "Collect", "html_details": "PCO edit"}

    def submit(**data):
        return client.post(
            "/service/501/pco/sync", data=data, headers={"Accept": "application/json"}
        ).json

    review = submit()
    assert review["preview"]["conflicts"]
    assert review["preview"]["groups"]["Update in plan"] == ["Collect"]
    assert submit(review_token=review["review_token"])["changed"]
    assert not calls
    assert (
        submit(review_token=review["review_token"], confirm_removals="yes")[
            "sync_status"
        ]
        == "success"
    )


def test_publishing_and_disconnect_respect_worker_lock(plan, app):
    from ordinarium.pco_batch_jobs import (
        claim_pco_service_sync,
        release_pco_service_sync,
    )
    import time

    client, _, calls = plan
    path = "/service/501/pco/sync"
    headers = {"Accept": "application/json"}
    review = client.post(path, headers=headers).json
    with app.app_context():
        assert claim_pco_service_sync(501, "worker", int(time.time()) + 180)
    form = {"review_token": review["review_token"]}
    assert client.post(path, headers=headers, data=form).status_code == 409
    assert client.post("/service/501/pco/unlink", headers=headers).status_code == 409
    assert not calls
    with app.app_context():
        assert release_pco_service_sync(501, "worker")
    assert (
        client.post(path, headers=headers, data=form).json["sync_status"] == "success"
    )
    assert len(calls) == 1
