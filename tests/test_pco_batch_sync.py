import time

import pytest

from ordinarium.db import get_db
from ordinarium.pco_client import PcoApiError


def _enable_pco_feature(app, user_id):
    with app.app_context():
        db = get_db()
        db.execute(
            "update users set feature_flags=? where id=?",
            ('{"pco_sync": true}', user_id),
        )
        db.execute(
            "insert into pco_connections (user_id, access_token) values (?, ?)",
            (user_id, "token"),
        )
        db.commit()


@pytest.fixture(autouse=True)
def mock_plan_reads(monkeypatch):
    monkeypatch.setattr("ordinarium.pco_sync.list_plan_items", lambda *_: [])
    monkeypatch.setattr(
        "ordinarium.pco_plan_operations.list_plans_by_title", lambda *_: []
    )
    monkeypatch.setattr("ordinarium.pco_plan_operations.list_plan_times", lambda *_: [])


def _post_batch_sync_and_wait(client, payload):
    review = client.post("/services/pco/batch-sync", json=payload)
    assert review.status_code == 200, review.text
    assert review.json["review_html"]
    payload = dict(
        payload, review_token=review.json["review_token"], confirm_removals=True
    )
    response = client.post(
        "/services/pco/batch-sync",
        json=payload,
        headers={"Accept": "application/json"},
    )
    assert response.status_code == 202
    queued = response.get_json()
    assert queued["ok"] is True
    assert queued["job_id"]
    assert queued["status_url"]
    for _attempt in range(100):
        status_response = client.get(
            queued["status_url"], headers={"Accept": "application/json"}
        )
        assert status_response.status_code == 200
        status_payload = status_response.get_json()
        if status_payload["status"] in {"succeeded", "failed"}:
            return queued, status_payload
        time.sleep(0.02)
    raise AssertionError("PCO batch sync job did not finish.")


def test_services_pco_batch_sync_enforces_limit(app, auth_client):
    client, user_id = auth_client
    _enable_pco_feature(app, user_id)
    rows = [{"service_id": index + 1, "mode": "skip"} for index in range(26)]
    response = client.post(
        "/services/pco/batch-sync",
        json={"rows": rows, "pco_plan_time": "10:00", "pco_plan_tz_offset": "0"},
        headers={"Accept": "application/json"},
    )
    assert response.status_code == 400
    payload = response.get_json()
    assert payload["ok"] is False
    assert "up to 25 services" in payload["error"]


def test_services_pco_batch_sync_sanitizes_auth_errors(app, auth_client, monkeypatch):
    from ordinarium.pco_client import PcoAuthError

    client, user_id = auth_client
    _enable_pco_feature(app, user_id)
    monkeypatch.setattr(
        "ordinarium.service_pco_routes.get_valid_pco_connection",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            PcoAuthError("provider response contained sensitive diagnostics")
        ),
    )

    response = client.post(
        "/services/pco/batch-sync",
        json={"rows": [{"service_id": 1, "mode": "skip"}]},
        headers={"Accept": "application/json"},
    )

    assert response.status_code == 400
    assert response.get_json() == {
        "ok": False,
        "error": "Planning Center authorization failed.",
    }


def test_services_pco_batch_sync_queues_one_opaque_message_per_row(
    app, auth_client, monkeypatch
):
    client, user_id = auth_client
    _enable_pco_feature(app, user_id)
    app.config["QUEUE_SERVICE_URL"] = "http://queue.internal"
    published = []

    monkeypatch.setattr(
        "ordinarium.service_pco_routes.get_valid_pco_connection",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            AssertionError("queued web request must not decrypt or refresh OAuth")
        ),
    )
    monkeypatch.setattr(
        "ordinarium.service_pco_routes._start_pco_batch_sync_worker",
        lambda *_args: (_ for _ in ()).throw(
            AssertionError("queued web request must not start a thread")
        ),
    )
    monkeypatch.setattr(
        "ordinarium.service_pco_routes.publish_pco_row",
        lambda **message: published.append(message),
    )

    response = client.post(
        "/services/pco/batch-sync",
        json=_queued_payload(),
        headers={"Accept": "application/json"},
    )

    assert response.status_code == 202
    job_id = response.get_json()["job_id"]
    assert len(published) == 2
    assert all(set(message) == {"job_id", "row_id", "user_id"} for message in published)
    assert all(message["job_id"] == job_id for message in published)
    assert all(message["user_id"] == user_id for message in published)
    assert len({message["row_id"] for message in published}) == 2


def test_services_pco_batch_sync_keeps_rows_pending_after_partial_publication(
    app, auth_client, monkeypatch
):
    from ordinarium.queue_publisher import QueuePublicationUnavailable

    client, user_id = auth_client
    _enable_pco_feature(app, user_id)
    app.config["QUEUE_SERVICE_URL"] = "http://queue.internal"
    published = []

    def publish(**message):
        published.append(message)
        if len(published) == 1:
            raise QueuePublicationUnavailable("unavailable")

    monkeypatch.setattr("ordinarium.service_pco_routes.publish_pco_row", publish)
    response = client.post(
        "/services/pco/batch-sync",
        json=_queued_payload(),
        headers={"Accept": "application/json"},
    )
    status_response = client.get(response.get_json()["status_url"])

    assert response.status_code == 202
    assert len(published) == 2
    assert status_response.get_json()["status"] == "queued"
    assert [row["status"] for row in status_response.get_json()["results"]] == [
        "pending",
        "pending",
    ]


def _queued_payload():
    return {
        "rows": [
            {"service_id": 901, "mode": "skip"},
            {"service_id": 902, "mode": "skip"},
        ],
        "pco_plan_time": "10:00",
        "pco_plan_tz_offset": "0",
    }


def test_services_pco_batch_sync_handles_mixed_modes(
    app, auth_client, service_factory, monkeypatch
):
    client, user_id = auth_client
    _enable_pco_feature(app, user_id)
    service_factory(user_id=user_id, service_id=301, service_date="2099-01-04")
    service_factory(
        user_id=user_id,
        service_id=302,
        service_date="2099-01-11",
        title="Second Sunday",
    )
    service_factory(user_id=user_id, service_id=303, service_date="2099-01-18")
    with app.app_context():
        db = get_db()
        db.execute(
            """
            insert into service_pco_links (
              service_id,
              pco_service_type_id,
              pco_service_type_name,
              pco_plan_id,
              pco_plan_title
            ) values (?, ?, ?, ?, ?)
            """,
            (301, "type-linked", "Linked type", "plan-linked", "Linked Plan"),
        )
        db.execute(
            """
            insert into service_pco_links (
              service_id,
              pco_service_type_id,
              pco_service_type_name,
              pco_plan_id,
              pco_plan_title
            ) values (?, ?, ?, ?, ?)
            """,
            (303, "type-old", "Old type", "plan-old", "Old Plan"),
        )
        db.commit()

    created_titles = {}
    sync_calls = []

    def fake_create_plan(
        _base_url, _access_token, _service_type_id, title, _plan_date, _series_title
    ):
        plan_id = f"created-{title.replace(' ', '-').lower()}"
        created_titles[plan_id] = title
        return {"data": {"id": plan_id, "attributes": {"title": f"{title} (PCO)"}}}

    def fake_create_plan_time(
        _base_url,
        _access_token,
        _service_type_id,
        _plan_id,
        _plan_date,
        _plan_time,
        _tz_offset_minutes,
    ):
        return None

    def fake_fetch_plan(_base_url, _access_token, _service_type_id, plan_id):
        return {"data": {"id": plan_id, "attributes": {"title": "Overridden plan"}}}

    def fake_sync_service_plan(
        service_id,
        _user_id,
        _access_token,
        _base_url,
        service_type_id,
        plan_id,
        sync_mode="delta",
        reviewed=None,
    ):
        sync_calls.append((service_id, service_type_id, plan_id, sync_mode))
        return {"synced_at": "2099-01-01T10:00:00", "item_count": 1}

    monkeypatch.setattr("ordinarium.pco_plan_operations.create_plan", fake_create_plan)
    monkeypatch.setattr(
        "ordinarium.pco_plan_operations.create_plan_time", fake_create_plan_time
    )
    monkeypatch.setattr("ordinarium.service_pco_routes.fetch_plan", fake_fetch_plan)
    monkeypatch.setattr(
        "ordinarium.service_pco_routes.sync_service_plan", fake_sync_service_plan
    )

    _queued, payload = _post_batch_sync_and_wait(
        client,
        {
            "rows": [
                {"service_id": 301, "mode": "sync_linked"},
                {
                    "service_id": 302,
                    "mode": "create_new",
                    "pco_service_type_id": "type-created",
                    "pco_service_type_name": "Created type",
                },
                {
                    "service_id": 303,
                    "mode": "link_existing",
                    "pco_service_type_id": "type-override",
                    "pco_service_type_name": "Override type",
                    "pco_plan_id": "plan-override",
                },
            ],
            "pco_plan_time": "10:00",
            "pco_plan_tz_offset": "0",
        },
    )
    assert payload["ok"] is True
    assert payload["status"] == "succeeded"
    assert payload["summary"] == {"total": 3, "success": 3, "failed": 0, "skipped": 0}
    statuses = [row["status"] for row in payload["results"]]
    assert statuses == ["success", "success", "success"]
    assert (301, "type-linked", "plan-linked", "delta") in sync_calls
    assert (303, "type-override", "plan-override", "delta") in sync_calls
    with app.app_context():
        db = get_db()
        links = db.execute("""
            select service_id, pco_service_type_id, pco_plan_id, last_sync_status
            from service_pco_links
            where service_id in (301, 302, 303)
            order by service_id
            """).fetchall()
        link_map = {row["service_id"]: row for row in links}
        assert link_map[301]["pco_plan_id"] == "plan-linked"
        assert link_map[301]["last_sync_status"] == "success"
        assert link_map[302]["pco_service_type_id"] == "type-created"
        assert link_map[302]["pco_plan_id"] in created_titles
        assert link_map[302]["last_sync_status"] == "success"
        assert link_map[303]["pco_plan_id"] == "plan-override"
        assert link_map[303]["last_sync_status"] == "success"


def test_batch_rejects_retired_modes(app, auth_client):
    client, user_id = auth_client
    _enable_pco_feature(app, user_id)
    for mode in ("adopt_linked", "reset_existing", "reset_linked"):
        response = client.post(
            "/services/pco/batch-sync",
            json={
                "rows": [{"service_id": 801, "mode": mode}],
                "pco_plan_time": "10:00",
                "pco_plan_tz_offset": "0",
            },
        )
        assert response.status_code == 400
        assert response.json["error"] == "Invalid batch action."


def test_services_pco_batch_sync_rejects_duplicate_plan_targets(
    app, auth_client, service_factory
):
    client, user_id = auth_client
    _enable_pco_feature(app, user_id)
    service_factory(user_id=user_id, service_id=401, service_date="2099-02-01")
    service_factory(user_id=user_id, service_id=402, service_date="2099-02-08")
    response = client.post(
        "/services/pco/batch-sync",
        json={
            "rows": [
                {
                    "service_id": 401,
                    "mode": "link_existing",
                    "pco_service_type_id": "dup-type",
                    "pco_plan_id": "dup-plan",
                },
                {
                    "service_id": 402,
                    "mode": "link_existing",
                    "pco_service_type_id": "dup-type",
                    "pco_plan_id": "dup-plan",
                },
            ],
            "pco_plan_time": "10:00",
            "pco_plan_tz_offset": "0",
        },
    )
    assert response.status_code == 400
    assert "same Planning Center plan" in response.json["error"]


def test_services_pco_batch_sync_limits_to_upcoming(app, auth_client, service_factory):
    client, user_id = auth_client
    _enable_pco_feature(app, user_id)
    service_factory(user_id=user_id, service_id=501, service_date="2000-01-01")
    response = client.post(
        "/services/pco/batch-sync",
        json={
            "rows": [
                {
                    "service_id": 501,
                    "mode": "create_new",
                    "pco_service_type_id": "type-created",
                }
            ],
            "pco_plan_time": "10:00",
            "pco_plan_tz_offset": "0",
        },
    )
    assert response.status_code == 400
    assert "not upcoming" in response.json["error"]


def test_services_pco_batch_sync_create_new_imports_selected_template(
    app, auth_client, service_factory, monkeypatch
):
    client, user_id = auth_client
    _enable_pco_feature(app, user_id)
    service_factory(
        user_id=user_id,
        service_id=701,
        service_date="2099-04-05",
        title="Template service",
    )
    calls = []

    def fake_create_plan(
        _base_url, _access_token, service_type_id, title, _plan_date, _series_title
    ):
        calls.append(("create_plan", service_type_id, title))
        return {"data": {"id": "created-template-plan", "attributes": {"title": title}}}

    def fake_create_plan_time(*_args):
        calls.append(("create_plan_time", _args[3]))

    def fake_import_plan_template(
        _base_url, _access_token, service_type_id, plan_id, template_id
    ):
        calls.append(("import_plan_template", service_type_id, plan_id, template_id))

    def fake_sync_service_plan(
        service_id,
        _user_id,
        _access_token,
        _base_url,
        service_type_id,
        plan_id,
        sync_mode="delta",
        reviewed=None,
    ):
        calls.append(
            ("sync_service_plan", service_id, service_type_id, plan_id, sync_mode)
        )
        return {"synced_at": "2099-04-01T10:00:00", "item_count": 1}

    monkeypatch.setattr("ordinarium.pco_plan_operations.create_plan", fake_create_plan)
    monkeypatch.setattr(
        "ordinarium.pco_plan_operations.create_plan_time", fake_create_plan_time
    )
    monkeypatch.setattr(
        "ordinarium.pco_plan_operations.import_plan_template",
        fake_import_plan_template,
    )
    monkeypatch.setattr(
        "ordinarium.service_pco_routes.sync_service_plan", fake_sync_service_plan
    )

    _queued, payload = _post_batch_sync_and_wait(
        client,
        {
            "rows": [
                {
                    "service_id": 701,
                    "mode": "create_new",
                    "pco_service_type_id": "type-created",
                    "pco_service_type_name": "Created type",
                    "pco_plan_template_id": "template-1",
                }
            ],
            "pco_plan_time": "10:00",
            "pco_plan_tz_offset": "0",
        },
    )

    assert payload["ok"] is True
    assert payload["summary"] == {"total": 1, "success": 1, "failed": 0, "skipped": 0}
    assert payload["results"][0]["status"] == "success"
    assert calls == [
        ("create_plan", "type-created", "Template service"),
        ("create_plan_time", "created-template-plan"),
        (
            "import_plan_template",
            "type-created",
            "created-template-plan",
            "template-1",
        ),
        ("sync_service_plan", 701, "type-created", "created-template-plan", "delta"),
    ]


def test_services_pco_batch_sync_template_import_failure_does_not_link(
    app, auth_client, service_factory, monkeypatch
):
    client, user_id = auth_client
    _enable_pco_feature(app, user_id)
    service_factory(
        user_id=user_id,
        service_id=702,
        service_date="2099-04-08",
        title="Template failure",
    )
    sync_calls = []

    monkeypatch.setattr(
        "ordinarium.pco_plan_operations.create_plan",
        lambda *_args: {
            "data": {
                "id": "created-template-failure",
                "attributes": {"title": "Template failure"},
            }
        },
    )
    monkeypatch.setattr(
        "ordinarium.pco_plan_operations.create_plan_time",
        lambda *_args: None,
    )

    def fake_import_plan_template(*_args):
        raise PcoApiError("Template import failed.", status_code=400)

    monkeypatch.setattr(
        "ordinarium.pco_plan_operations.import_plan_template",
        fake_import_plan_template,
    )
    monkeypatch.setattr(
        "ordinarium.service_pco_routes.sync_service_plan",
        lambda *args: sync_calls.append(args),
    )

    _queued, payload = _post_batch_sync_and_wait(
        client,
        {
            "rows": [
                {
                    "service_id": 702,
                    "mode": "create_new",
                    "pco_service_type_id": "type-created",
                    "pco_plan_template_id": "template-1",
                }
            ],
            "pco_plan_time": "10:00",
            "pco_plan_tz_offset": "0",
        },
    )

    assert payload["ok"] is True
    assert payload["summary"] == {"total": 1, "success": 0, "failed": 1, "skipped": 0}
    assert payload["results"][0]["status"] == "failed"
    assert "Template import failed" in payload["results"][0]["error"]
    assert sync_calls == []
    with app.app_context():
        db = get_db()
        link = db.execute(
            "select service_id from service_pco_links where service_id=?",
            (702,),
        ).fetchone()
        assert link is None


def test_services_page_places_pco_batch_action_in_upcoming_section(
    app, auth_client, service_factory
):
    client, user_id = auth_client
    _enable_pco_feature(app, user_id)
    service_factory(user_id=user_id, service_id=601, service_date="2099-03-01")
    service_factory(user_id=user_id, service_id=602, service_date="2000-03-01")
    response = client.get("/services")
    assert response.status_code == 200
    body = response.data.decode("utf-8")
    toggle_index = body.find('id="services-pco-batch-toggle"')
    past_index = body.find("<h3>Past services</h3>")
    assert toggle_index != -1
    assert past_index != -1
    assert toggle_index < past_index
    assert "Apply this service type to all editable rows?" in body
    assert (
        "Apply this template to all editable create-new rows with this service type?"
        in body
    )
    assert "Optional template scaffolding." not in body
    assert 'id="service-pco-batch-service-type"' not in body
    assert 'id="service-pco-batch-apply-type"' not in body


def test_queued_worker_matches_web_review_for_multiple_services(
    app, auth_client, service_factory, monkeypatch
):
    from container_role_apps import create_jobs_app
    from ordinarium.pco_job_processor import process_pco_row_message

    client, owner = auth_client
    _enable_pco_feature(app, owner)
    app.config["QUEUE_SERVICE_URL"] = "http://queue.internal"
    messages = []
    monkeypatch.setattr(
        "ordinarium.service_pco_routes.publish_pco_row",
        lambda **message: messages.append(message),
    )
    items = {
        501: {"type": "custom", "text": "**Welcome** <b>today</b>"},
        502: {"house_use_applied": True, "text": "Prayer[^1]\n\n[^1]: Note"},
    }
    for service_id in items:
        service_factory(owner, service_id, service_date="2099-01-04")
    with app.app_context():
        db = get_db()
        db.executemany(
            "insert into service_pco_links(service_id,pco_service_type_id,pco_plan_id) values (?, 'type', ?)",
            [(key, str(key)) for key in items],
        )
        db.commit()
    monkeypatch.setattr(
        "ordinarium.pco_sync._load_service_plan",
        lambda service_id, owner: (
            {"service_date": "2099-01-04", "revision": 0},
            [dict(items[service_id], token="text:1", title="Opening")],
        ),
    )
    published = {}

    def publish(service_id, *args, reviewed, **kwargs):
        published[service_id] = reviewed["payloads"][0]["payload"]["data"][
            "attributes"
        ]["html_details"]
        return {}

    monkeypatch.setattr("ordinarium.service_pco_routes.sync_service_plan", publish)
    path = "/services/pco/batch-sync"
    payload = {
        "pco_plan_time": "10:00",
        "pco_plan_tz_offset": "0",
        "rows": [{"service_id": key, "mode": "sync_linked"} for key in items],
    }
    review = client.post(path, json=payload)
    assert review.status_code == 200, review.text
    payload["review_token"] = review.json["review_token"]
    queued = client.post(path, json=payload).json
    assert len(messages) == 2
    monkeypatch.setenv("ORDINARIUM_CONTAINER_ROLE", "pco-jobs")
    worker = create_jobs_app()
    worker.config.update(TESTING=True, DATABASE=app.config["DATABASE"])
    for message in messages:
        with worker.test_request_context("/jobs/pco/rows/process"):
            process_pco_row_message(message)
    status = client.get(queued["status_url"]).json
    assert status["summary"]["success"] == 2, status["results"]
    assert "<strong>Welcome</strong> &lt;b&gt;" in published[501]
    assert 'class="footnotes"' in published[502]


def _scheduled_service(app, owner, service_factory, sid, day, clock):
    import json

    service_factory(owner, sid, service_date=day, title="Sunday")
    with app.app_context():
        db = get_db()
        db.execute(
            "update services set planning_metadata=? where id=?",
            (json.dumps({"time": clock, "zone": "America/New_York"}), sid),
        )
        db.commit()


def test_pco_creation_times_are_reviewed_and_preserved_in_each_queued_row(
    app, auth_client, service_factory, monkeypatch
):
    from ordinarium.pco_job_processor import process_pco_row_message
    from ordinarium.pco_sync import _build_plan_time_range

    client, owner = auth_client
    _enable_pco_feature(app, owner)
    app.config["QUEUE_SERVICE_URL"] = "http://queue.internal"
    messages = []
    starts = []
    monkeypatch.setattr(
        "ordinarium.service_pco_routes.publish_pco_row",
        lambda **message: messages.append(message),
    )
    monkeypatch.setattr(
        "ordinarium.pco_plan_operations.create_plan",
        lambda *_: {"data": {"id": str(len(starts) + 1)}},
    )

    def capture(base, token, kind, plan, day, clock, offset):
        starts.append(_build_plan_time_range(day, clock, offset)[0])

    monkeypatch.setattr("ordinarium.pco_plan_operations.create_plan_time", capture)
    monkeypatch.setattr(
        "ordinarium.service_pco_routes.sync_service_plan", lambda *args, **kwargs: {}
    )
    payload = {"rows": []}
    for sid, day, clock in [
        (601, "2099-03-01", "08:00"),
        (602, "2099-03-15", "08:00"),
        (603, "2099-03-15", "10:00"),
        (604, "2099-03-22", "10:00"),
    ]:
        _scheduled_service(app, owner, service_factory, sid, day, clock)
        payload["rows"].append(
            dict(
                service_id=sid,
                mode="create_new",
                pco_service_type_id="type",
                pco_plan_zone="Europe/London",
            )
        )
    path = "/services/pco/batch-sync"
    review = client.post(path, json=payload)
    assert review.status_code == 200, review.text
    assert "08:00 America/New_York (UTC-05:00)" in review.json["review_html"]
    assert "10:00 America/New_York (UTC-04:00)" in review.json["review_html"]
    payload["review_token"] = review.json["review_token"]
    payload["rows"][1]["pco_plan_time"] = "11:30"
    assert client.post(path, json=payload).status_code == 409
    assert not messages
    del payload["rows"][1]["pco_plan_time"]
    queued = client.post(path, json=payload)
    assert queued.status_code == 202, queued.text
    with app.app_context():
        db = get_db()
        db.execute("update services set revision=revision+1 where id=604")
        db.commit()
        for message in messages:
            process_pco_row_message(message)
    assert starts == [
        "2099-03-01T13:00:00Z",
        "2099-03-15T12:00:00Z",
        "2099-03-15T14:00:00Z",
    ]
    status = client.get(queued.json["status_url"]).json
    assert status["summary"]["failed"] == 1


def test_single_plan_time_review_uses_selected_date_and_dst_occurrence(
    app, auth_client, service_factory, monkeypatch
):
    client, owner = auth_client
    _enable_pco_feature(app, owner)
    _scheduled_service(app, owner, service_factory, 610, "2027-03-07", "08:00")
    writes = []
    monkeypatch.setattr(
        "ordinarium.pco_plan_operations.create_plan",
        lambda *_: {"data": {"id": "plan"}},
    )
    monkeypatch.setattr(
        "ordinarium.pco_plan_operations.create_plan_time",
        lambda *args: writes.append(args[-3:]),
    )
    path = "/service/610/pco/link"
    form = dict(
        mode="create",
        pco_plan_title="Test",
        pco_service_type_id="type",
        pco_plan_time="02:30",
        pco_plan_date="2027-03-14",
        pco_plan_zone="Europe/London",
        review_schedule="1",
    )
    assert "does not exist" in client.post(path, data=form).json["error"]
    form.update(pco_plan_date="2027-11-07", pco_plan_time="01:30")
    assert "occurs twice" in client.post(path, data=form).json["error"]
    for fold, expected in [("0", 240), ("1", 300)]:
        form["pco_plan_fold"] = fold
        result = client.post(path, data=form).json
        assert result["schedule"]["offset"] == expected
    assert not writes
    form.pop("review_schedule")
    assert client.post(path, data=form).status_code == 409
    form.pop("pco_plan_zone")
    assert client.post(path, data=form).status_code == 409
    assert not writes
    form.update(schedule_stamp=result["stamp"], pco_plan_fold="0")
    assert client.post(path, data=form).status_code == 409
    form["pco_plan_fold"] = "1"
    assert client.post(path, data=form).status_code == 302
    assert writes == [("2027-11-07", "01:30", "300")]
