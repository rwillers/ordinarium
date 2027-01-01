"""Chromium coverage for reading choices. Run with browser_text_library.py."""

import os
from pathlib import Path

from playwright.sync_api import expect

from browser_text_library import planner


def test_reading_picker(planner, auth_client, service_factory):
    page = planner
    page.goto("/service/101")
    first = page.locator('[data-lesson-kind="lesson_1"]')
    change = first.locator("[data-service-option-edit]")
    dialog = page.get_by_role("dialog")
    capture = os.environ.get("READING_SCREENSHOTS")
    for width in [1280, 768, 390, 320]:
        page.set_viewport_size({"width": width, "height": 880})
        change.focus()
        page.keyboard.press("Enter")
        expect(dialog.locator("[data-reading-choice]")).to_be_focused()
        expect(dialog.locator("[data-reading-portion]")).to_have_value("short")
        expect(dialog.locator("#service-option-preview-content")).to_contain_text(
            "14:3-9"
        )
        assert dialog.evaluate("node => node.scrollWidth <= node.clientWidth")
        if capture:
            page.screenshot(path=Path(capture) / f"p3reading-after-{width}.png")
        page.keyboard.press("Escape")
        expect(change).to_be_focused()
    change.click()
    dialog.locator("[data-reading-portion]").select_option("long")
    dialog.locator("[data-reading-source]").select_option("WEB")
    dialog.locator("[data-reading-display]").select_option("full")
    dialog.locator("[data-reading-source]").select_option("NIV")
    expect(dialog.locator("[data-reading-display]")).to_have_value("reference")
    dialog.locator("[data-reading-source]").select_option("WEB")
    expect(dialog.locator("[data-reading-display]")).to_have_value("full")
    dialog.get_by_role("button", name="Save", exact=True).click()
    expect(first.locator("[data-reading-summary]")).to_contain_text("14:1-9")
    page.reload()
    change.click()
    expect(dialog.locator("[data-reading-display]")).to_have_value("full")
    expect(dialog.locator("[data-reading-source]")).to_have_value("WEB")
    page.keyboard.press("Escape")
    page.get_by_role("button", name="Undo", exact=True).click()
    expect(first.locator("[data-reading-summary]")).to_contain_text("14:3-9")

    _, owner = auth_client
    service_factory(
        owner, 301, service_date="2027-03-27", observance_handle="EasterEve"
    )
    page.goto("/service/301")
    extras = page.locator(".extra-readings")
    extras.locator("summary").click()
    vigil = extras.locator('[data-lesson-kind="vigil_psalm"]')
    vigil.get_by_role("button").click()
    dialog.locator("[data-reading-choice]").select_option(index=1)
    dialog.locator("[data-reading-source]").select_option("NEW_COVERDALE")
    dialog.get_by_role("button", name="Save", exact=True).click()
    expect(vigil.locator("[data-reading-summary]")).to_contain_text("New Coverdale")
    page.reload()
    extras.locator("summary").click()
    expect(vigil.locator("[data-reading-summary]")).to_contain_text("Psalm (114)")
    expect(vigil.locator("[data-reading-summary]")).to_contain_text("New Coverdale")
