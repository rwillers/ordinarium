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


def test_coverdale_display_and_custom_range(planner, app):
    from ordinarium.scripture_activation import confirm_preview

    page = planner
    app.config.update(WEB_DISABLED=True)
    with app.app_context():
        confirm_preview()
    page.goto("/service/101")
    psalm = page.locator('[data-lesson-kind="psalm"]')
    edit = psalm.locator("[data-service-option-edit]")
    edit.click()
    dialog = page.get_by_role("dialog")
    source = dialog.locator("[data-reading-source]")
    display = dialog.locator("[data-reading-display]")
    choice = dialog.locator("[data-reading-choice]")
    preview = dialog.locator("#service-option-preview-content")
    expect(source.locator("option[value=WEB]")).to_have_count(0)
    source.select_option("NEW_COVERDALE")
    expect(display).to_be_visible()
    display.select_option("full")
    source.select_option("NIV")
    expect(display).to_be_hidden()
    expect(display).to_have_value("reference")
    source.select_option("NEW_COVERDALE")
    expect(display).to_have_value("full")
    choice.select_option("custom")
    dialog.locator("[data-legacy-lesson-custom-input]").fill("Psalm 119:1–8")
    expect(dialog.get_by_role("status").filter(has_text="whole psalm")).to_be_visible()
    page.wait_for_function(
        "document.querySelector('#service-option-preview-content').innerText.length > 300"
    )
    expect(preview).to_contain_text("119")
    assert preview.inner_text().count("*") >= 8
    assert preview.locator("br").count() >= 8
    for width in (1280, 768, 390, 320):
        page.set_viewport_size({"width": width, "height": 880})
        assert dialog.evaluate("node => node.scrollWidth <= node.clientWidth")
        assert page.evaluate(
            "document.documentElement.scrollWidth <= window.innerWidth"
        )
        capture = os.environ.get("READING_SCREENSHOTS")
        if capture:
            dialog.evaluate("node => node.scrollTop = 0")
            page.screenshot(path=Path(capture) / f"coverdale-{width}.png")
            preview.evaluate("node => node.scrollIntoView({block: 'center'})")
            page.screenshot(path=Path(capture) / f"coverdale-preview-{width}.png")
    dialog.get_by_role("button", name="Save", exact=True).click()
    expect(psalm.locator("[data-reading-summary]")).to_contain_text("Full text")
    page.reload()
    edit.click()
    expect(display).to_have_value("full")
    expect(source).to_have_value("NEW_COVERDALE")
    expect(choice).to_have_value("custom")
    expect(dialog.locator("[data-legacy-lesson-custom-input]")).to_have_value(
        "Psalm 119:1–8"
    )
