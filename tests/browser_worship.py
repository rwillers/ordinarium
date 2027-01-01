"""Opt-in Playwright checks with local fixtures and all external requests blocked."""

import os
from pathlib import Path
from playwright.sync_api import expect
from browser_text_library import planner
from test_reading_rendering import readings, procession_service


def capture(page, name):
    if folder := os.getenv("READING_SCREENSHOTS"):
        page.screenshot(path=Path(folder) / f"{name}.png")


def test_vigil_resume(planner, auth_client, service_factory):
    page = planner
    client, owner = auth_client
    day = "2027-03-27"
    choices = readings(**{f"psalm:{i}": "Psalm 23" for i in range(1, 4)})
    service_factory(
        owner,
        711,
        service_date=day,
        observance_handle="EasterEve",
        lesson_overrides=choices,
        rite="Anglican Standard Text",
    )
    page.add_init_script(
        """
        Object.defineProperty(document, 'fullscreenEnabled', {value:false})
        Object.defineProperty(navigator, 'wakeLock', {value:undefined})
    """
    )
    page.goto("/service/711/view")
    start = page.get_by_role("button", name="Celebrate")
    sections = page.locator("[data-sections]")
    start.press("Enter")
    expect(sections).to_be_focused()
    sections.press("Enter")
    expect(page.locator("[data-wake]")).to_be_disabled()
    expect(page.locator("[data-wake-status]")).to_contain_text("available")
    page.keyboard.press("Escape")
    expect(sections).to_be_focused()
    sections.click()
    page.get_by_role("button", name="3 · Response").press("Enter")
    row = page.locator('[data-reader-token="reading:psalm:3#1"]')
    expect(row.locator("h3")).to_be_focused()
    paragraph = row.locator("p").last
    paragraph.evaluate("p=>p.scrollIntoView({block:'start'})")
    expect(paragraph).to_be_in_viewport()
    page.set_viewport_size(dict(width=768, height=640))
    expect(paragraph).to_be_in_viewport()
    page.reload()
    start.click()
    expect(paragraph).to_be_in_viewport()
    capture(page, "vigil-resume")
    page.locator("[data-exit]").click()
    expect(start).to_be_focused()
    assert (
        client.post(
            "/service/711/lesson-passage",
            data=dict(
                lesson_key="psalm:3",
                lesson_mode="omit",
                source="WEB",
                display="reference",
                portion="long",
            ),
            headers={"Accept": "application/json"},
        ).status_code
        == 200
    )
    page.reload()
    start.click()
    expect(page.locator(".worship-resume")).to_contain_text("no longer here")
    page.locator("[data-continue]").click()
    expect(page.locator(".worship-resume")).to_be_hidden()


def test_celebrate_view(planner, app, auth_client, service_factory):
    page = planner
    path, _ = procession_service(app, auth_client, service_factory)
    page.add_init_script(
        """
        Object.defineProperty(navigator, 'wakeLock', {value: {request: async () => {
            window.lock = new EventTarget()
            window.lock.release = async () => { window.released = true }
            return window.lock
        }}})
    """
    )
    page.goto(path + "/view")
    reader = page.locator("#text")
    page.get_by_role("button", name="Celebrate").click()
    page.wait_for_function(
        "!document.fullscreenEnabled || !!document.fullscreenElement"
    )
    for width in (1280, 768, 390, 320):
        page.set_viewport_size(dict(width=width, height=844))
        expect(page.locator("[data-exit]")).to_be_in_viewport()
        assert reader.evaluate("node=>node.scrollWidth <= node.clientWidth")
        capture(page, f"celebrate-{width}")
        page.locator("[data-sections]").click()
        expect(page.get_by_role("dialog")).to_be_visible()
        capture(page, f"sections-{width}")
        page.get_by_role("button", name="Close", exact=True).click()
    page.locator("[data-sections]").click()
    page.locator("[data-wake]").check()
    expect(page.locator("[data-wake-status]")).to_contain_text("stay awake")
    page.locator("[data-close]").first.click()
    page.locator("[data-exit]").click()
    page.wait_for_function("window.released && !document.fullscreenElement")
    expect(page.get_by_role("button", name="Celebrate")).to_be_focused()
