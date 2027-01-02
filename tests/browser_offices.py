"""Exercise Office settings through Plan, history and Edit liturgy in Chromium."""

import os
from pathlib import Path
from playwright.sync_api import expect
from browser_text_library import planner


def test_office_settings(planner, auth_client, service_factory):
    page = planner
    _, owner = auth_client
    service_factory(
        owner,
        303,
        rite="Morning Prayer",
        service_date="2027-03-09",
        title="Morning Prayer",
        season="Lent",
    )
    page.goto("/service/303")
    trigger = page.locator("[data-office-open]:visible")
    settings = page.locator("#office-settings")
    expect(page.locator("[value=penitential]")).to_have_count(0)
    expect(page.locator(".plan-row [data-service-option-edit]")).to_have_count(0)
    expect(page.locator(".office-preview").first).to_be_visible()

    def field(key):
        return settings.locator(f'[name="office.{key}"]')

    def capture(tag):
        page.evaluate("document.fonts.ready")
        for width in (320, 390, 768, 1280):
            page.set_viewport_size(dict(width=width, height=900))
            assert page.evaluate(
                "document.documentElement.scrollWidth <= window.innerWidth"
            )
            if settings.is_visible():
                assert settings.evaluate("el=>el.scrollWidth<=el.clientWidth")
            folder = os.getenv("ORDINARIUM_SCREENSHOTS")
            if folder:
                page.screenshot(path=Path(folder) / f"{tag}-{width}.png")

    capture("office-plan")
    preview = page.locator(".office-preview").first
    preview.locator("summary").click()
    expect(preview.locator("p").first).to_be_visible()
    preview.locator("summary").click()
    trigger.click()
    expect(field("officiant")).to_have_value("lay")
    expect(field("absolution")).to_be_hidden()
    field("officiant").select_option("priest")
    expect(field("absolution")).to_be_visible()
    capture("office-settings")
    settings.locator("summary").filter(has_text="Leading the Office").click()
    settings.locator("summary").filter(has_text="Psalms and lessons").click()
    expect(field("pair")).to_be_hidden()
    field("holy_day").select_option("yes")
    expect(field("pair")).to_be_visible()
    field("holy_day").select_option("regular")
    expect(field("distribution")).to_be_hidden()
    field("lessons").select_option("two-year")
    expect(field("distribution")).to_be_visible()
    field("psalm_selection").fill("119:1–8")
    capture("office-psalm")
    settings.locator("summary").filter(has_text="Invitatory and canticles").click()
    field("antiphon").select_option("beauty")
    settings.locator("summary").filter(has_text="Sermon and conclusion").click()
    field("sermon").select_option("lessons")
    with page.expect_navigation():
        settings.get_by_role("button", name="Save changes").click()
    expect(page.locator(".plan-row").filter(has_text="119:1–8")).to_have_count(1)
    trigger.click()
    expect(field("officiant")).to_have_value("priest")
    expect(field("lessons")).to_have_value("two-year")
    expect(field("antiphon")).to_have_value("beauty")
    expect(field("sermon")).to_have_value("lessons")
    page.keyboard.press("Escape")
    expect(trigger).to_be_focused()
    page.get_by_role("button", name="Undo", exact=True).click()
    expect(page.locator(".plan-row").filter(has_text="119:1–8")).to_have_count(0)
    trigger.click()
    expect(field("officiant")).to_have_value("lay")
    page.keyboard.press("Escape")
    page.get_by_role("link", name="Edit liturgy", exact=True).click()
    expect(trigger).to_be_visible()
    capture("office-edit")
    trigger.click()
    expect(field("officiant")).to_have_value("lay")
