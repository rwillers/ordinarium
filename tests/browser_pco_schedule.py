"""Opt-in browser check for Planning Center defaults, per-date times and review.

Use the same Playwright setup as tests/browser_service_editor.py.
"""

import json
import os
from threading import Thread

from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server


from ordinarium.db import get_db
from test_pco_batch_sync import _enable_pco_feature


def test_plan_schedule_in_browser(app, auth_client, service_factory, monkeypatch):
    client, owner = auth_client
    _enable_pco_feature(app, owner)
    for sid, day, clock, service_type in [
        (101, "2099-03-01", "08:00", "early"),
        (102, "2099-03-15", "10:00", "removed"),
    ]:
        service_factory(owner, sid, service_date=day, title="Sunday")
        with app.app_context():
            db = get_db()
            db.execute(
                "update services set planning_metadata=? where id=?",
                (
                    json.dumps(
                        dict(
                            time=clock,
                            zone="America/New_York",
                            pco_service_type_id=service_type,
                            pco_plan_template_id="lent",
                        )
                    ),
                    sid,
                ),
            )
            db.commit()
    monkeypatch.setattr(
        "ordinarium.service_overview_routes.list_service_types",
        lambda *_: [
            {"id": key, "attributes": {"name": key.title()}}
            for key in ("main", "early")
        ],
    )
    monkeypatch.setattr(
        "ordinarium.service_pco_routes.list_plans_for_date", lambda *_: []
    )
    monkeypatch.setattr(
        "ordinarium.service_pco_routes.list_plan_templates",
        lambda *_: [{"id": "lent", "attributes": {"name": "Lent"}}],
    )

    def offline(*args, **kwargs):
        raise AssertionError("Unexpected external request")

    monkeypatch.setattr("requests.sessions.Session.request", offline)
    with make_server("127.0.0.1", 0, app, threaded=True) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}"
            cookie_name = app.config["SESSION_COOKIE_NAME"]
            with sync_playwright() as api:
                browser = api.chromium.launch(
                    executable_path=os.getenv("CHROMIUM_PATH")
                )
                page = browser.new_page(timezone_id="Europe/London")
                page.context.add_cookies(
                    [
                        {
                            "name": cookie_name,
                            "value": client.get_cookie(cookie_name).value,
                            "url": url,
                        }
                    ]
                )
                page.route(
                    "**/*",
                    lambda route: (
                        route.continue_()
                        if route.request.url.startswith(url + "/")
                        else route.abort()
                    ),
                )
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))

                page.set_default_timeout(6000)
                page.goto(url + "/service/101?planning_center=1")
                page.locator('[data-pco-link-mode="create"]').click()
                form = page.locator('[data-pco-link-form="create"]')
                expect(form.locator("[data-pco-service-type]")).to_have_value("early")
                expect(form.locator("[data-pco-template-select]")).to_have_value("lent")
                expect(form.locator("[name=pco_plan_time]")).to_have_value("08:00")
                messages = []

                def dismiss(prompt):
                    messages.append(prompt.message)
                    prompt.dismiss()

                page.on("dialog", dismiss)
                with page.expect_event("dialog"):
                    form.locator("[type=submit]").click()
                assert "08:00 America/New_York (UTC-05:00)" in messages[0]
                page.goto(url + "/services")
                for sid in (101, 102):
                    page.locator(
                        f'#services-upcoming-table tr[data-service-id="{sid}"] input[type=checkbox]'
                    ).check()
                page.locator("#services-pco-batch-toggle").click()
                rows = page.locator("[data-service-pco-batch-row]")
                expect(rows.first.locator("[data-batch-template]")).to_have_value(
                    "lent"
                )
                expect(rows.last.locator("[data-batch-service-type]")).to_have_value("")
                rows.last.locator("[data-batch-service-type]").select_option("main")
                expect(rows.last.locator("[data-batch-template]")).to_be_enabled()
                expect(rows.last.locator("[data-batch-template]")).to_have_value("")
                page.locator("#service-pco-batch-run").click()
                review = page.locator("#batch-review")
                expect(review).to_contain_text("08:00 America/New_York (UTC-05:00)")
                expect(review).to_contain_text("10:00 America/New_York (UTC-04:00)")
                rows.last.locator("[data-batch-time]").fill("11:30")
                expect(review).not_to_be_visible()
                assert not errors
                browser.close()
        finally:
            server.shutdown()
            thread.join()
