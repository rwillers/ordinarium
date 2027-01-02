"""Run with Playwright and CHROMIUM_PATH. The local planner blocks external requests."""

import os
from pathlib import Path

from playwright.sync_api import expect
from browser_date_review import planner


def test_plan_and_celebrate_compline(planner):
    page = planner
    settings = page.locator("#office-settings")
    trigger = page.locator("[data-office-open]:visible")

    def capture(tag):
        page.evaluate("document.fonts.ready")
        for width in (320, 390, 768, 1280):
            page.set_viewport_size(dict(width=width, height=900))
            assert page.evaluate(
                "document.documentElement.scrollWidth <= window.innerWidth"
            )
            if settings.is_visible():
                assert settings.evaluate("el => el.scrollWidth <= el.clientWidth")
            if folder := os.getenv("ORDINARIUM_SCREENSHOTS"):
                page.screenshot(path=Path(folder) / f"compline-{tag}-{width}.png")

    page.goto("/services?add=1&date=2027-03-09")
    rites = page.locator("#service-rite-select")
    expect(rites.locator('optgroup[label="Daily Office"] option')).to_have_text(
        ["Morning Prayer", "Evening Prayer", "Compline"]
    )
    rites.select_option("Compline")
    submit = page.locator("[data-service-add-submit]")
    expect(submit).to_have_text("Create service")
    expect(page.locator("#date-summary")).to_contain_text("Compline")
    capture("new")
    submit.click()
    expect(page.locator("#plan-observance-display")).to_contain_text(
        "Tuesday, March 9, 2027"
    )
    expect(page.locator("#plan-observance-display")).to_contain_text("Compline")
    expect(page.locator("[value=penitential]")).to_have_count(0)
    expect(page.locator(".plan-row [data-service-option-edit]")).to_have_count(0)
    capture("plan")
    trigger.click()
    expect(
        settings.locator('[name="office.lessons"], [name="office.psalms"]')
    ).to_have_count(0)
    capture("settings")

    def office_field(key):
        field = settings.locator(f'[name="office.{key}"]')
        if not field.is_visible():
            field.locator("xpath=ancestor::details").locator("summary").click()
        return field

    reading = office_field("night_reading")
    reading.select_option(index=1)
    saved_reading = reading.input_value()
    office_field("night_psalms").select_option("custom")
    psalms = office_field("psalm_selection")
    psalms.fill("31:1–6; 91")
    office_field("night_reading").select_option("custom")
    office_field("first").fill("John 3:16")
    settings.locator("summary").filter(has_text="Prayers").click()
    checks = settings.locator("[data-collects] input")
    checks.first.check()
    checks.nth(1).check()
    capture("prayers")
    with page.expect_navigation():
        settings.get_by_role("button", name="Save changes").click()
    page.reload()
    expect(page.locator(".plan-row").filter(has_text="31:1–6; 91")).to_have_count(1)
    trigger.click()
    expect(psalms).to_have_value("31:1–6; 91")
    expect(reading).to_have_value("custom")
    expect(office_field("first")).to_have_value("John 3:16")
    reading.select_option(saved_reading)
    expect(settings.locator('[name="office.first"]')).to_be_hidden()
    expect(settings.locator("[data-collects] input:checked")).to_have_count(2)
    with page.expect_navigation():
        settings.get_by_role("button", name="Save changes").click()
    expect(page.locator(".plan-row").filter(has_text="John 3:16")).to_have_count(0)
    trigger.click()
    expect(reading).to_have_value(saved_reading)
    page.keyboard.press("Escape")
    expect(trigger).to_be_focused()
    page.get_by_role("button", name="Service actions").click()
    page.get_by_role("menuitem", name="View liturgy").click()
    expect(page.locator("#text h1")).to_contain_text("Compline")
    expect(page.locator("#text")).to_contain_text("31:1–6; 91")
    capture("view")
    page.get_by_role("button", name="Celebrate").click()
    sections = page.locator("[data-sections]")
    expect(sections).to_be_focused()
    capture("worship")
    sections.click()
    panel = page.locator("[data-section-panel]")
    expect(panel).to_be_visible()
    expect(panel.locator("[data-section-list]")).to_contain_text("Psalm")
    expect(panel.locator("[data-section-list]")).not_to_contain_text("Sermon")
    capture("sections")
    panel.get_by_role("button", name="Close").click()
    page.locator("[data-exit]").click()
    expect(page.locator("[data-celebrate]")).to_be_visible()
