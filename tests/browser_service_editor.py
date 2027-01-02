"""Opt-in browser regression for service editing.

Install playwright in the test environment and run playwright install chromium,
or set CHROMIUM_PATH to a local Chromium executable. Run explicitly with
pytest tests/browser_service_editor.py to keep the Python suite browser-free.
"""

import os
from threading import Thread

from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server


def test_edit_service_in_browser(app, auth_client, service_factory):
    client, owner = auth_client
    service_factory(owner, 101, service_date="2099-01-04")
    assert client.post(
        "/service/101/custom-element",
        data={"title": "Notices", "text": "Original", "autosave": "1"},
    ).json["ok"]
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
                page = browser.new_page()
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
                page.goto(url + "/service/101")
                actions = page.get_by_role("button", name="Service actions", exact=True)
                actions.press("Enter")
                expect(
                    page.get_by_role("menuitem", name="View liturgy")
                ).to_be_focused()
                page.keyboard.press("ArrowDown")
                expect(
                    page.get_by_role("menuitem", name="Prepare documents")
                ).to_be_focused()
                page.keyboard.press("ArrowDown")
                expect(
                    page.get_by_role("menuitem", name="Export to PDF")
                ).to_be_focused()
                page.keyboard.press("Escape")
                expect(actions).to_be_focused()
                actions.press("Enter")
                page.keyboard.press("Tab")
                expect(
                    page.get_by_role("menuitem", name="View liturgy")
                ).not_to_be_visible()

                page.set_viewport_size({"width": 390, "height": 810})
                editor = page.get_by_role("dialog", name="Edit custom element")
                edit = page.get_by_role("button", name="Edit Notices", exact=True)
                edit.click()
                page.route(
                    "**/custom-element",
                    lambda route: route.fulfill(
                        status=503, json={"error": "Temporary failure"}
                    ),
                )
                editor.locator("textarea").fill("Keep this text")
                page.keyboard.press("Escape")
                retry = editor.get_by_role("button", name="Retry save")
                expect(retry).to_be_visible()
                expect(editor.get_by_text("Temporary failure")).to_be_visible()
                expect(editor.locator("textarea")).to_have_value("Keep this text")
                page.unroute("**/custom-element")
                retry.click()
                expect(editor.get_by_role("status")).to_have_text("Saved")
                editor.get_by_role("button", name="Close").click()
                expect(edit).to_be_focused()
                edit.click()
                editor.locator("textarea").fill("Updated before closing")
                page.keyboard.press("Escape")
                expect(editor).not_to_be_visible()
                page.reload()
                edit.click()
                expect(editor.locator("textarea")).to_have_value(
                    "Updated before closing"
                )
                assert not errors
                browser.close()
        finally:
            server.shutdown()
            thread.join()
