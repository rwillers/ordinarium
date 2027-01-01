"""Opt-in Chromium tests. Follow the instructions in browser_service_editor.py."""

import os
from threading import Thread

import pytest
from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server


@pytest.fixture()
def planner(app, auth_client, service_factory):
    client, owner = auth_client
    service_factory(
        owner,
        101,
        service_date="2024-12-01",
        title="Advent",
        lesson_overrides={"gospel": "John 3:16"},
    )
    service_factory(owner, 102, service_date="2099-01-04", title="Epiphany")
    assert client.post(
        "/service/101/custom-element",
        data={"title": "Dinner", "text": "Parish supper", "autosave": "1"},
    ).json["ok"]
    with make_server(
        "127.0.0.1", 0, app, threaded=True
    ) as server, sync_playwright() as api:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}"
            name = app.config["SESSION_COOKIE_NAME"]
            browser = api.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
            page = browser.new_page(
                base_url=url,
                viewport={"width": 390, "height": 844},
                timezone_id="America/Los_Angeles",
            )
            page.set_default_timeout(6000)
            page.context.add_cookies(
                [{"name": name, "value": client.get_cookie(name).value, "url": url}]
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
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            yield page
            assert not errors
        finally:
            server.shutdown()
            thread.join()


def test_favorite_preview_insert_and_undo(planner):
    page = planner
    page.goto("/services")
    page.get_by_text("Search past services", exact=True).click()
    search = page.get_by_role("searchbox")
    search.fill("Parish supper")
    search.press("Enter")
    result = page.locator("[data-results] summary", has_text="Dinner").first
    expect(result).to_contain_text("Sunday, December 1, 2024")
    expect(result.locator(".library-excerpt")).to_have_text("Parish supper")
    result.click()
    expect(result.locator(".library-excerpt")).to_be_hidden()
    for width in (320, 390, 768, 1100):
        page.set_viewport_size({"width": width, "height": 844})
        assert page.evaluate(
            "document.documentElement.scrollWidth <= window.innerWidth"
        )
        assert page.locator("#services-past-table").evaluate(
            "table => table.parentElement.scrollWidth <= table.parentElement.clientWidth"
        )
    page.set_viewport_size({"width": 390, "height": 844})
    page.get_by_role("button", name="Add to favorites").click()
    expect(page.get_by_role("button", name="Remove favorite")).to_be_visible()
    page.goto("/service/102")
    page.locator("[data-custom-add]").first.focus()
    page.keyboard.press("Enter")
    editor = page.get_by_role("dialog")
    editor.locator("[data-library] > summary").click()
    editor.locator("[data-results] summary", has_text="Dinner").click()
    expect(editor.locator("textarea")).to_have_value("")
    editor.get_by_role("button", name="Use this selection").click()
    expect(editor.locator("textarea")).to_have_value("Parish supper")
    editor.get_by_role("button", name="Save", exact=True).click()
    expect(page.locator("[data-custom-title='Dinner']")).to_have_count(1)
    page.get_by_role("button", name="Undo", exact=True).click()
    expect(page.locator("[data-custom-title='Dinner']")).to_have_count(0)


@pytest.mark.parametrize(
    "kind, heading",
    [
        ("lesson_1", "Lessons (1)"),
        ("psalm", "Psalter"),
        ("lesson_2", "Lessons (2)"),
        ("gospel", "Gospel"),
        ("collect_of_the_day", "Collect"),
        ("proper_preface", "Sursum"),
        ("offertory_sentence", "Offertory"),
    ],
)
def test_reuse_and_undo_in_existing_pickers(planner, kind, heading):
    page = planner
    page.goto("/service/102")
    if kind == "offertory_sentence":
        row = page.locator("tr[data-offertory-row]")
        attr = "data-offertory-sentence-id"
        field = "[data-legacy-offertory-select]"
    elif kind in ("collect_of_the_day", "proper_preface"):
        row = page.locator(f'tr[data-proper-key="{kind}"]')
        attr = "data-proper-selected-id"
        field = "[data-legacy-proper-select]"
    else:
        row = page.locator(f'tr[data-lesson-kind="{kind}"]')
        attr = "data-lesson-custom"
        field = "[data-legacy-lesson-custom-input]"
    expect(row).to_have_attribute(attr, "")
    row.locator("[data-service-option-edit]").click()
    editor = page.get_by_role("dialog")
    editor.locator("[data-library] > summary").click()
    editor.locator("[data-browse]").select_option("past")
    editor.locator("[data-results] summary", has_text=heading).click()
    editor.get_by_role("button", name="Use this selection").click()
    selected = editor.locator(field).input_value()
    assert selected
    if kind == "gospel":
        assert selected == "John 3:16"
    editor.get_by_role("button", name="Save", exact=True).click()
    expect(row).to_have_attribute(attr, selected)
    page.get_by_role("button", name="Undo", exact=True).click()
    expect(row).to_have_attribute(attr, "")


def test_compare_mobile_and_desktop(planner):
    page = planner
    page.goto("/services")
    page.get_by_role("link", name="Compare services", exact=True).click()
    page.locator("[name=service_id]").select_option("102")
    page.locator("[name=against]").select_option("service:101")
    page.get_by_role("button", name="Compare", exact=True).click()
    expect(page.get_by_text("Gospel override", exact=True)).to_be_visible()
    expect(page.get_by_text("Dinner · Unmatched", exact=True).first).to_be_visible()
    for width in [390, 768, 1100]:
        page.set_viewport_size({"width": width, "height": 820})
        assert page.evaluate(
            "document.documentElement.scrollWidth <= window.innerWidth"
        )
    page.get_by_role("link", name="Return to service").click()
    page.get_by_role("button", name="Service actions", exact=True).click()
    page.get_by_role("menuitem", name="Compare with template").click()
    expect(
        page.get_by_text("This service has no original template", exact=False)
    ).to_be_visible()


def test_compare_copied_custom_element_with_its_template(
    planner, app, auth_client, tmp_path
):
    import re
    from ordinarium.db import get_db

    client, owner = auth_client
    path = "/service/101/copy-elements"
    data = dict(service_ids="102")
    preview = client.post(path, data=data)
    data["revision"] = re.search('name="revision" value="([^"]+)"', preview.text)[1]
    assert client.post(path, data=data).status_code == 302
    assert (
        client.post(
            "/services/templates", data=dict(name="Sunday dinner", source_id=102)
        ).status_code
        == 302
    )
    with app.app_context():
        key = (
            get_db()
            .execute("select id from service_templates where user_id=?", (owner,))
            .fetchone()[0]
        )
        custom = (
            get_db()
            .execute("select id from service_custom_elements where service_id=102")
            .fetchone()[0]
        )
    page = planner
    page.goto("/services/compare?service_id=102&against=service:101")
    expect(page.get_by_text("Gospel override", exact=True)).to_be_visible()
    expect(page.get_by_text("Uncertain match", exact=False)).to_have_count(0)
    page.goto(f"/services/compare?service_id=102&against=template:{key}")
    expect(page.get_by_text("No differences", exact=False)).to_be_visible()
    assert client.post(
        "/service/102/custom-element",
        data=dict(custom_id=custom, title="Dinner", text="Potluck", autosave=1),
    ).json["ok"]
    page.reload()
    expect(page.get_by_text("Dinner", exact=True).first).to_be_visible()
    expect(page.get_by_text("Uncertain match", exact=False)).to_have_count(0)
    for width in [320, 390, 768, 1280]:
        page.set_viewport_size({"width": width, "height": 820})
        assert page.evaluate(
            "document.documentElement.scrollWidth <= window.innerWidth"
        )
        page.screenshot(path=tmp_path / f"lineage-{width}.png", full_page=True)
