"""Cold-start the installed reader with a persistent, disposable browser profile."""

import os
from threading import Thread
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server


def test_cold_start(app, auth_client, service_factory, tmp_path):
    client, owner = auth_client
    service_factory(
        owner, 714, service_date="2027-03-21", observance_handle="PalmSunday"
    )
    with make_server(
        "127.0.0.1", 0, app, threaded=True
    ) as server, sync_playwright() as api:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        root = f"http://127.0.0.1:{server.server_port}"

        def launch(offline=False):
            context = api.chromium.launch_persistent_context(
                str(tmp_path / "browser"),
                executable_path=os.getenv("CHROMIUM_PATH"),
                base_url=root,
                viewport=dict(width=768, height=1024),
                offline=offline,
            )
            page = context.pages[0]
            page.set_default_timeout(10000)
            page.on("pageerror", lambda error: errors.append(str(error)))
            return context, page

        def capture(name):
            if folder := os.getenv("OFFLINE_SHOTS"):
                page.screenshot(path=Path(folder) / f"{name}.png")

        errors = []
        context, page = launch()
        key = app.config["SESSION_COOKIE_NAME"]
        cookie = dict(name=key, value=client.get_cookie(key).value, url=root)
        try:
            context.add_cookies([cookie])
            page.goto("/service/714/view")
            page.get_by_role("button", name="Save offline").click()
            save = page.locator("[data-download-now]")
            expect(save).to_be_visible()
            for width in (320, 390, 1280, 768):
                page.set_viewport_size({"width": width, "height": 950})
                assert page.locator("dialog[open]").evaluate(
                    "node=>node.scrollWidth <= node.clientWidth"
                )
                capture(f"save-{width}")
            save.click()
            expect(page.locator("[data-summary]")).to_contain_text(
                "Saved on this device"
            )
            page.get_by_role("button", name="Done").click()
            page.goto("/")
            expect(page.get_by_role("link", name="Saved services")).to_be_visible()
            urls = page.evaluate(
                "async()=> (await Promise.all((await caches.keys()).map(async key=>(await caches.open(key)).keys()))).flat().map(r=>r.url)"
            )
            assert urls and all(url.startswith(root + "/static/") for url in urls)
            page.goto("/service/714/view")
            page.locator("[data-save-copy]").click()
            expect(save).to_be_visible()
            other = context.new_page()
            other.goto("/saved")
            other.get_by_role("button", name="Keep a week longer").click()
            expect(other.locator("[role=status]").first).to_contain_text("Updated")
            other.close()
            save.click()
            expect(page.locator("[data-summary]")).to_contain_text("another tab")
            page.reload()
            page.locator("[data-save-copy]").click()
            expect(save).to_be_visible()
            context.set_offline(True)
            save.click()
            expect(page.locator("[data-summary]")).to_contain_text("previous copy")
            context.close()
            # Chromium can still send service worker requests in emulated offline mode.
            port = server.server_port
            server.shutdown()
            thread.join()
            server.server_close()
            context, page = launch(True)
            page.goto("/")
            expect(page.locator("#saved-services article")).to_have_count(1)
            for width in (320, 390, 1280, 768):
                page.set_viewport_size({"width": width, "height": 950})
                assert page.evaluate(
                    "document.documentElement.scrollWidth <= innerWidth"
                )
                capture(f"shelf-{width}")
            page.get_by_role("button", name="Celebrate").click()
            page.locator("[data-sections]").click()
            capture("reader")
            page.locator("[data-section-list] button").nth(3).click()
            page.locator("[data-exit]").click()
            expect(
                page.get_by_role("button", name="Keep a week longer")
            ).to_be_visible()
            page.get_by_role("button", name="Keep a week longer").click()
            expect(page.locator("[role=status]").first).to_contain_text("Updated")
            server = make_server("127.0.0.1", port, app, threaded=True)
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            context.set_offline(False)
            context.add_cookies([cookie])
            page.goto("/logout")
            page.wait_for_function("!localStorage.getItem('ordinarium.savedAccount')")
            page.goto("/saved")
            expect(page.get_by_text("No saved copies", exact=False)).to_be_visible()
            assert not errors
        finally:
            context.close()
            server.shutdown()
            thread.join()
            server.server_close()
