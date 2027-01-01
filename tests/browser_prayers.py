"""Run explicitly with Playwright and CHROMIUM_PATH."""

import os
from pathlib import Path

from playwright.sync_api import expect

from browser_text_library import planner


def test_prayer_picker(planner):
    page = planner
    page.set_default_timeout(20000)
    page.goto("/service/102")
    page.locator("[data-custom-add]").first.press("Enter")
    editor = page.get_by_role("dialog")
    root = editor.locator("[data-prayers]")
    page.route("**/occasional-prayers.json", lambda r: r.abort(), times=1)
    root.locator(":scope > summary").press("Enter")
    expect(root.get_by_role("status")).to_contain_text("Could not load")
    root.get_by_role("button", name="Try again").click()
    query = root.get_by_role("searchbox")
    query.fill("xwz123")
    expect(root.get_by_role("status")).to_contain_text("No matching")
    for source in ["David Taylor", "Andrewes 2019"]:
        query.fill(source)
        root.locator("[data-results] summary").first.click()
        expect(root.locator("[data-results] details[open] a")).to_be_visible()
        expect(root.get_by_role("button", name="Use this prayer")).to_have_count(0)
    query.fill("thanksgiving 1928")
    expect(root.locator("[data-results] summary")).to_contain_text(
        "Merciful Providence"
    )
    for width in (1280, 768, 390, 320):
        page.set_viewport_size({"width": width, "height": 844})
        assert editor.evaluate("el => el.scrollWidth <= el.clientWidth + 1")
    query.fill("sick person 1928")
    root.locator("[data-results] summary").press("Enter")
    preview = root.locator("[data-results] p")
    expect(preview).to_contain_text("servant for whom")
    expect(preview.locator("strong")).to_have_text("Amen.")
    root.get_by_label("Name (optional)").fill("Mary")
    root.get_by_label("Pronouns").select_option("she")
    expect(preview).to_contain_text("servant Mary for whom")
    expect(preview).to_contain_text("upon her")
    expect(preview).to_contain_text("she may dwell")
    for width in (1280, 768, 390, 320):
        page.set_viewport_size({"width": width, "height": 844})
        root.locator("[data-results]").evaluate("el => el.scrollTop = 0")
        root.locator(":scope > summary").evaluate(
            "el => el.scrollIntoView({block:'start'})"
        )
        assert editor.evaluate("el => el.scrollWidth <= el.clientWidth + 1")
        assert root.locator("[data-results]").evaluate(
            "el => el.scrollWidth <= el.clientWidth + 1"
        )
        if folder := os.getenv("ORDINARIUM_SCREENSHOTS"):
            page.screenshot(path=Path(folder) / f"prayers-after-{width}.png")
    editor.locator("textarea").fill("Unfinished draft")
    page.once("dialog", lambda dialog: dialog.dismiss())
    root.get_by_role("button", name="Use this prayer").press("Enter")
    expect(editor.locator("textarea")).to_have_value("Unfinished draft")
    page.once("dialog", lambda dialog: dialog.accept())
    root.get_by_role("button", name="Use this prayer").press("Enter")
    expect(editor.locator("textarea")).to_be_focused()
    saved = editor.locator("textarea").input_value()
    assert "servant Mary for whom" in saved and "**Amen.**" in saved
    assert "https://occasionalprayers.com/tec1928/32.html" in saved
    editor.get_by_role("button", name="Save", exact=True).click()
    selected = page.locator("[data-custom-title='For a Sick Person']")
    expect(selected).to_have_count(1)
    page.get_by_role("button", name="Undo", exact=True).click()
    expect(selected).to_have_count(0)
