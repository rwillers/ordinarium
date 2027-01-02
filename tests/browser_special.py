"""Opt-in special liturgy planner checks. See browser_service_editor.py."""

import os
from pathlib import Path

from playwright.sync_api import expect
from browser_text_library import planner


def capture(page, tag):
    page.evaluate("document.fonts.ready")
    for width in (320, 390, 768, 1280):
        page.set_viewport_size(dict(width=width, height=900))
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        settings = page.locator("#office-settings")
        if settings.is_visible():
            assert settings.evaluate("el=>el.scrollWidth<=el.clientWidth")
            assert settings.locator(".office-groups").evaluate(
                "el=>el.scrollWidth<=el.clientWidth"
            )
        if folder := os.getenv("ORDINARIUM_SCREENSHOTS"):
            page.screenshot(path=Path(folder) / f"{tag}-{width}.png")


def open_plan(page, owner, service_factory, slug, day, title, season):
    service_factory(
        owner,
        307,
        rite="Anglican Standard Text",
        service_date=day,
        title=title,
        season=season,
        service_option_values={"special.rite": slug},
    )
    page.goto("/service/307")
    expect(page.locator(".plan-row[draggable=true]")).to_have_count(0)
    expect(page.locator(".plan-row input[name=ordinaries]:visible")).to_have_count(0)
    expect(page.locator("[data-plan-preset-select]")).to_have_count(0)
    capture(page, slug + "-plan")
    trigger = page.get_by_role("button", name="Liturgy settings")
    trigger.click()
    return trigger, page.locator("#office-settings")


def save(page, settings):
    with page.expect_navigation():
        settings.get_by_role("button", name="Save changes").click()


def test_ash_settings(planner, auth_client, service_factory):
    page = planner
    trigger, settings = open_plan(
        page,
        auth_client[1],
        service_factory,
        "ash",
        "2027-02-10",
        "Ash Wednesday",
        "Lent",
    )
    expect(page.locator('[data-proper-key="proper_preface"]')).to_have_count(0)
    capture(page, "ash-settings")
    leader = settings.locator('[name="special.leader"]')
    leader.select_option("authorized")
    expect(settings.locator("[data-authorization]")).to_be_visible()
    expect(settings.locator('[name="special.communion"]')).to_be_hidden()
    expect(settings.locator('[name="special.absolution"]')).to_be_hidden()
    settings.locator('[name="special.ashes"]').select_option("no")
    capture(page, "ash-authorized")
    save(page, settings)
    gospel = page.locator('[data-plan-token="special:ash:reading"]')
    expect(gospel.locator("[data-reading-summary]")).to_contain_text("Matthew")
    expect(gospel.locator("[data-service-option-edit]")).to_be_visible()
    expect(page.locator('[data-plan-token="special:ash:pardon"]')).to_have_count(1)
    expect(page.locator('[data-plan-token="special:ash:ashes"]')).to_have_count(0)
    trigger.click()
    expect(leader).to_have_value("authorized")
    page.keyboard.press("Escape")
    expect(trigger).to_be_focused()
    page.get_by_role("button", name="Undo", exact=True).click()
    expect(page.locator('[data-plan-token="special:ash:ashes"]')).to_have_count(1)
    page.get_by_role("link", name="Edit liturgy", exact=True).click()
    trigger.click()
    expect(leader).to_have_value("priest")
