import os
from pathlib import Path
from playwright.sync_api import expect
from browser_text_library import planner
from test_reading_rendering import procession_service, readings


def test_full_passage(planner, auth_client, service_factory):
    page = planner
    _, owner = auth_client
    service_factory(
        owner,
        777,
        service_date="2027-03-07",
        lesson_overrides=readings(gospel="John 3:16-18"),
    )
    page.goto("/service/777/view")
    verse = page.get_by_text("For God so loved", exact=False).last
    expect(verse).to_be_visible()
    for width in (1280, 768, 390, 320):
        page.set_viewport_size({"width": width, "height": 820})
        verse.evaluate("node=>node.scrollIntoView({block:'center'})")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        if folder := os.getenv("READING_SCREENSHOTS"):
            page.screenshot(path=Path(folder) / f"passage-{width}.png")


def test_owner_print_hides_navigation(planner, app, auth_client, service_factory):
    page = planner
    path, reference = procession_service(app, auth_client, service_factory)
    page.goto(path + "/view")
    nav = page.locator(".liturgy-nav")
    citation = page.get_by_role("heading", level=6, name=reference)
    expect(nav).to_be_visible()
    expect(citation).to_be_visible()
    for width in (320, 390, 1280):
        page.set_viewport_size({"width": width, "height": 844})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert nav.get_by_role("link").evaluate_all(
            "links => links.every(link => link.offsetHeight >= 44 && link.offsetWidth >= 44)"
        )
        if folder := os.getenv("READING_SCREENSHOTS"):
            page.screenshot(path=Path(folder) / f"owner-screen-{width}.png")
        page.emulate_media(media="print")
        expect(nav).to_be_hidden()
        expect(citation).to_be_visible()
        if folder:
            page.screenshot(path=Path(folder) / f"owner-print-{width}.png")
        page.emulate_media(media="screen")
        expect(nav).to_be_visible()
