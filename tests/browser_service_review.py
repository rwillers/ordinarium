from browser_text_library import planner
from test_reading_rendering import readings
import os
from pathlib import Path
from playwright.sync_api import expect


def test_review_journey(planner, auth_client, service_factory):
    page = planner
    _, owner = auth_client
    service_factory(
        owner,
        891,
        service_date="2027-03-07",
        lesson_overrides=readings(gospel="John 3:16a"),
    )
    page.goto("/service/891/export.docx")
    for width in (1280, 768, 390, 320):
        page.set_viewport_size({"width": width, "height": 820})
        expect(page.get_by_role("heading", name="Review service")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        if folder := os.getenv("REVIEW_SHOTS"):
            page.screenshot(path=Path(folder) / f"review-{width}.png")
    page.get_by_text("Check in Plan").first.click()
    expect(
        page.locator("[data-lesson-kind=gospel] [data-service-option-edit]")
    ).to_be_focused()
    page.get_by_text("Return to review").click()
    expect(page.get_by_role("checkbox").first).to_be_visible()
    for box in page.get_by_role("checkbox").all():
        box.check()
    with page.expect_download() as download:
        page.get_by_text("Download Word").click()
    assert download.value.suggested_filename.endswith(".docx")
