"""Run explicitly with Playwright and CHROMIUM_PATH for the planning workflows."""

import os
from pathlib import Path
from threading import Thread

import pytest
from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server

from test_planning_calendar import calendar_fixture


@pytest.fixture
def planner(app, auth_client):
    client, _ = auth_client
    with make_server(
        "127.0.0.1", 0, app, threaded=True
    ) as server, sync_playwright() as api:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}"
            browser = api.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
            page = browser.new_page(
                base_url=url, viewport={"width": 390, "height": 844}
            )
            page.set_default_timeout(7000)
            key = app.config["SESSION_COOKIE_NAME"]
            page.context.add_cookies(
                [dict(name=key, value=client.get_cookie(key).value, url=url)]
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
            page.on("pageerror", lambda e: errors.append(str(e)))
            yield page
            browser.close()
            assert not errors
        finally:
            server.shutdown()
            thread.join()


def check_layout(page, name):
    for width, suffix in [(390, "-phone"), (768, "-tablet"), (1260, "")]:
        page.set_viewport_size({"width": width, "height": 850})
        if folder := os.getenv("ORDINARIUM_SCREENSHOTS"):
            page.screenshot(path=Path(folder) / f"{name}{suffix}.png")
        assert page.evaluate(
            "document.documentElement.scrollWidth <= window.innerWidth"
        )


def test_date_review(planner):
    page = planner
    page.goto("/services?add=1&date=2027-03-07")
    expect(page.locator("[data-service-add-submit]")).to_have_text("Create service")
    page.goto("/services?add=1&mode=multiple&date=2027-03-07")
    page.locator("#service-multi-count").select_option("2")
    page.locator("[data-service-multi-generate]").click()
    page.locator("[data-service-add-submit]").click()
    expect(page.get_by_role("heading", name="Review dates")).to_be_visible()
    expect(page.locator("#total")).to_have_text("2 to create")
    expect(page.locator("#date-0 time")).to_have_text("Sunday, March 7, 2027")
    expect(page.get_by_role("navigation", name="Breadcrumb")).to_contain_text("→")
    check_layout(page, "pr2")
    page.locator("[data-action]").first.select_option("skip")
    page.locator("#date-1").get_by_text("Edit this service").click()
    page.locator("[name=location_1]").fill("Chapel")
    page.locator('[name=refresh][value="1"]').click()
    expect(page.locator("#date-1")).to_be_focused()
    expect(page.locator("[name=location_1]")).to_have_value("Chapel")
    expect(page.locator("[data-action]").first).to_have_value("skip")
    expect(page.locator("#total")).to_have_text("1 to create")


def test_seasonal_options(planner, auth_client, service_factory):
    page = planner
    client, owner = auth_client
    for key, name, choice in [
        (111, "Base service", "traditional"),
        (112, "Lent service", "contemporary"),
    ]:
        service_factory(
            owner,
            key,
            service_date="2099-01-04",
            service_option_values={"lords_prayer.form": choice},
        )
        assert (
            client.post(
                "/services/templates", data=dict(name=name, source_id=key)
            ).status_code
            == 302
        )
    page.goto("/services/presets")
    page.locator("input[name=name]").fill("Lenten prayers")
    page.locator("select[name=season]").select_option("Lent")
    page.locator("select[name=template_id]").select_option(
        label="Lent service · Renewed Ancient Text"
    )
    page.locator("input[value=service_option_values]").check()
    page.get_by_role("button", name="Save preset").click()
    expect(page.get_by_text("Lenten prayers", exact=True)).to_be_visible()
    page.goto("/services")
    page.locator("#templates .template-row").filter(has_text="Base service").locator(
        "[data-use-template]"
    ).click()
    page.locator("#service-date-input").fill("2027-03-07")
    expect(page.locator("#date-summary")).to_contain_text("Lent")
    page.locator("[data-service-add-submit]").click()
    options = page.locator("select[name=preset_0]")
    expect(options.locator("option:checked")).to_have_text("Lenten prayers")
    page.locator("summary").filter(has_text="Lenten prayers").click()
    expect(page.get_by_text("With preset")).to_be_visible()
    check_layout(page, "pr3")
    options.select_option("off")
    page.locator("[name=refresh][value=all]").click()
    expect(options).to_have_value("off")
    expect(page.get_by_text("With preset")).to_have_count(0)


def test_calendar(planner, app, auth_client, user_factory, service_factory):
    page = planner
    sunday = calendar_fixture(
        app, auth_client[1], user_factory(email="other@example.com"), service_factory
    )
    page.goto(f"/services/calendar?month={sunday:%Y-%m}")
    row = page.locator(f"[aria-labelledby=day-{sunday.day}]")
    expect(row.locator(".service-planned")).to_contain_text("08:00")
    expect(row.locator(".slot-needed")).to_contain_text("10:00")
    expect(page.locator("#page")).not_to_contain_text("Private service")
    check_layout(page, "pr4")
    page.get_by_role("link", name="Next month").click()
    page.get_by_role("link", name="Previous month").click()
    expect(row.locator(".service-planned")).to_contain_text("Early service")
    row.locator(".slot-needed").click()
    expect(page.locator("input[name=day]")).to_have_value(sunday.isoformat())
    expect(page.locator("input[name=time]").last).to_have_value("10:00")


def test_schedule_range(planner):
    page = planner
    page.goto("/services/schedule?day=2027-03-07")
    page.locator("select[name=span]").select_option("range")
    page.locator("input[name=end]").fill("2027-03-14")
    page.locator("input[name=time]").fill("08:00")
    page.locator("select[name=zone]").select_option("America/New_York")
    page.locator("#another").click()
    expect(page.locator("input[name=time]").last).to_be_focused()
    page.locator("input[name=time]").last.fill("10:00")
    page.locator("input[name=name]").fill("Sunday pattern")
    page.locator("input[name=active]").check()
    page.locator("[name=save]").click()
    expect(page.locator("[name=save]")).to_have_text("Update schedule")
    page.evaluate("window.scrollTo(0,0)")
    check_layout(page, "pr4-schedule")
    page.get_by_role("button", name="Review dates").click()
    expect(page.locator("#total")).to_have_text("4 to create")
    expect(page.locator("#date-3 h3")).to_contain_text("Sunday, March 14, 2027")


def test_failed_date_edit_retries_without_moving_service(
    planner, auth_client, service_factory
):
    page = planner
    client, owner = auth_client
    service_factory(
        owner,
        801,
        service_date="2027-03-07",
        observance_handle="LentIV",
        title="The Fourth Sunday in Lent",
    )
    assert (
        client.post(
            "/service/801/schedule",
            data=dict(revision=0, time="02:30", zone="America/New_York"),
        ).status_code
        == 302
    )
    page.goto("/service/801")
    # Plan stores the date in a hidden field. Simulate a date-changing client,
    # then use the normal autosave and retry controls for an inclusion change.
    page.locator("#plan-service-date").evaluate("node => node.value='2027-03-14'")
    handle = page.locator("#plan-meta-form [name=observance_handle]")
    handle.evaluate("node => node.value='LentV'")
    checkbox = page.locator(".plan-row input[type=checkbox]:checked").first
    checkbox_id = checkbox.get_attribute("id")
    page.locator(f'label[for="{checkbox_id}"]').click()
    error = page.locator("#plan-save-error")
    expect(error).to_be_visible()
    expect(error).to_contain_text("02:30 does not exist")
    expect(error).to_contain_text("Sunday, March 14, 2027")
    expect(error).to_contain_text("Retry to save your other edits")
    expect(handle).to_have_value("LentIV")
    expect(page.locator("#save-feedback")).to_have_text("Not saved")
    expect(page.locator("#plan-service-date")).to_have_value("2027-03-07")
    check_layout(page, "retry-date")
    page.get_by_role("button", name="Retry save", exact=True).click()
    expect(page.locator("#save-feedback")).to_have_text("Saved")
    expect(error).not_to_be_visible()
    page.reload()
    expect(page.locator("#plan-service-date")).to_have_value("2027-03-07")
    expect(page.locator("#" + checkbox_id)).not_to_be_checked()


def test_remove_only_copied_proper(planner, app, auth_client, service_factory):
    from ordinarium.db import get_db

    client, owner = auth_client
    service_factory(owner, 802, title="Original", service_date="2027-03-07")
    with app.app_context():
        db = get_db()
        db.execute(
            """update services set proper_overrides='{"collect_of_the_day":"9999999"}' where id=802"""
        )
        db.commit()
    page = planner
    page.goto("/services?add=1&date=2027-03-14")
    page.locator("#service-copy-fields").wait_for(state="attached")
    page.locator('input[name="mode"][value="copy"]').check()
    page.locator("#service-copy-select").select_option("802")
    for field in page.locator("#service-copy-fields input[name=fields]").all():
        field.set_checked(field.get_attribute("value") == "proper_overrides")
    expect(page.locator("[data-service-add-submit]")).to_have_text("Review dates")
    page.locator("[data-service-add-submit]").click()
    expect(
        page.get_by_text("The copied collect is unavailable.", exact=False).first
    ).to_be_visible()
    page.get_by_label("Use the appointed propers").check()
    page.locator('[name=refresh][value="0"]').click()
    expect(page.locator("#date-0")).to_be_focused()
    expect(page.locator(".service-source")).to_contain_text("Rite defaults")
    expect(page.locator("[name=omit_0]")).to_have_count(0)
    check_layout(page, "appointed-propers")
    page.locator("[name=confirm]").click()
    expect(page.locator("#plan-service-date")).to_have_value("2027-03-14")


def test_custom_schedule_and_explicit_confirmation(planner):
    page = planner
    page.goto("/services/schedule?day=2027-03-07&span=range&end=2027-03-14")
    page.locator("input[name=time]").fill("08:00")
    page.locator("select[name=zone]").select_option("America/New_York")
    repeat = page.locator("select[name=weekday]")
    repeat.select_option("custom")
    sunday = page.locator("input[name=selected_days][value='6']")
    sunday.uncheck()
    assert not page.locator("#schedule-days input").first.evaluate(
        "el => el.checkValidity()"
    )
    sunday.check()
    page.locator("input[name=selected_days][value='2']").check()
    check_layout(page, "schedule-choose-days")
    page.locator("input[name=name]").fill("Wednesday and Sunday")
    page.locator("[name=save]").click()
    expect(repeat).to_have_value("custom")
    expect(page.locator("#schedule-days input:checked")).to_have_count(2)
    page.get_by_role("button", name="Review dates").click()
    expect(page.locator("#total")).to_have_text("3 to create")
    expect(page.locator("#date-1 h3")).to_contain_text("Wednesday, March 10, 2027")
    page.locator("[name=action_1]").select_option("skip")
    page.locator("#date-0").get_by_text("Edit this service").click()
    location = page.locator("[name=location_0]")
    original = location.input_value()
    location.fill("Chapel")
    location.blur()
    location.fill(original)
    location.blur()
    primary = page.locator(".review-footer .primary-action")
    expect(primary).to_have_text("Review changes")
    primary.click()
    expect(primary).to_have_text("Create 2 services")
