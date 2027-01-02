"""Run explicitly with Playwright and CHROMIUM_PATH, as for browser_service_editor."""

import os
from threading import Thread
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server


def test_select_template_and_edit_schedule(app, auth_client, service_factory):
    client, owner = auth_client
    service_factory(owner, 101, service_date="2099-01-04")
    assert (
        client.post(
            "/services/templates",
            data={
                "source_id": 101,
                "name": "Early worship",
                "zone": "America/New_York",
                "time": "08:00",
                "export_format": "docx",
            },
        ).status_code
        == 302
    )
    with make_server("127.0.0.1", 0, app, threaded=True) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            origin = f"http://127.0.0.1:{server.server_port}"
            cookie = app.config["SESSION_COOKIE_NAME"]
            with sync_playwright() as api:
                browser = api.chromium.launch(
                    executable_path=os.getenv("CHROMIUM_PATH")
                )
                page = browser.new_page()
                page.context.add_cookies(
                    [
                        dict(
                            name=cookie,
                            value=client.get_cookie(cookie).value,
                            url=origin,
                        )
                    ]
                )
                page.route(
                    "**/*",
                    lambda route: (
                        route.continue_()
                        if route.request.url.startswith(origin + "/")
                        else route.abort()
                    ),
                )
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))

                def capture(name):
                    assert page.evaluate(
                        "document.documentElement.scrollWidth <= innerWidth"
                    )
                    if folder := os.getenv("ORDINARIUM_SCREENSHOTS"):
                        page.screenshot(
                            path=Path(folder) / f"defaults-{name}-{width}.png"
                        )

                for width in (1280, 768, 390):
                    page.set_viewport_size({"width": width, "height": 820})
                    page.goto(origin + "/services")
                    template = page.locator("[data-use-template]").get_attribute(
                        "data-use-template"
                    )
                    page.goto(f"{origin}/services/templates/{template}/preferences")
                    expect(
                        page.locator("select[name=zone] option:checked")
                    ).to_have_text("New York (Eastern)")
                    capture("preferences")
                    page.goto(origin + "/settings")
                    capture("personal")
                    page.locator("#parish summary").click()
                    page.locator("#parish select[name=zone]").select_option(
                        "America/Chicago"
                    )
                    capture("parish")
                    page.goto(origin + "/services")
                    page.locator("#new-service-template").click()
                    page.locator("#save-template-dialog summary").click()
                    capture("save")
                    page.keyboard.press("Escape")
                    page.locator("[data-use-template]").press("Enter")
                    dialog = page.locator("#service-add-modal")
                    expect(dialog.locator("#schedule-summary")).to_contain_text("08:00")
                    expect(dialog.locator("#schedule-summary")).to_contain_text(
                        "New York (Eastern)"
                    )
                    capture("closed")
                    dialog.locator("#schedule-summary").click()
                    dialog.locator(".share-modal-card").evaluate(
                        "el => el.scrollTop = el.scrollHeight"
                    )
                    capture("open")
                    if width == 1280 and os.getenv("ORDINARIUM_SCREENSHOTS"):
                        page.set_viewport_size({"width": width, "height": 1280})
                        capture("full")
                        page.set_viewport_size({"width": width, "height": 820})
                    dialog.locator("select[name=zone]").select_option("America/Chicago")
                    clock = dialog.locator("[name=time]")
                    clock.fill("09:00")
                    dialog.locator('[name="location"]').fill("Chapel")
                    dialog.locator('[name="mode"][value="defaults"]').check()
                    expect(clock).to_have_value("09:00")
                    expect(dialog.locator('[name="location"]')).to_have_value("Chapel")
                    dialog.locator('[name="mode"][value="template"]').check()
                    expect(clock).to_have_value("09:00")
                    expect(dialog.locator("select[name=zone]")).to_have_value(
                        "America/Chicago"
                    )
                    dialog.locator("#schedule-reset").click()
                    expect(dialog.locator("select[name=zone]")).to_have_value(
                        "America/New_York"
                    )
                    expect(clock).to_have_value("08:00")
                    assert dialog.locator(".share-modal-card").evaluate(
                        "node => node.scrollWidth <= node.clientWidth + 2"
                    )
                dialog.locator("#service-date-input").fill("2099-01-11")
                expect(dialog.locator("[data-service-add-submit]")).to_have_text(
                    "Create service"
                )
                dialog.locator("[data-service-add-submit]").click()
                page.get_by_role("button", name="Service actions", exact=True).click()
                menu = page.locator(".service-header-actions-menu")
                expect(
                    menu.locator('[role="menuitem"][data-export-format]')
                ).to_have_text(["Export to Word", "Export to PDF"])
                menu.get_by_text("Schedule and export preferences").click()
                expect(page.locator(".planning-preferences h3")).to_contain_text(
                    "January 11, 2099"
                )
                capture("service")
                page.locator("[name=time]").fill("09:30")
                page.get_by_role("button", name="Save changes").click()
                expect(
                    page.get_by_role("button", name="Service actions", exact=True)
                ).to_be_visible()
                assert not errors
                browser.close()
        finally:
            server.shutdown()
            thread.join()
