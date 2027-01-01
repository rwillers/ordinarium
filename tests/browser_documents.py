import os
from pathlib import Path

from playwright.sync_api import expect
from browser_text_library import planner


def test_prepare_documents(planner):
    page = planner
    page.goto("/service/102")
    page.get_by_role("button", name="Service actions").click()
    page.get_by_role("menuitem", name="Prepare documents").click()
    expect(page.get_by_role("heading", name="Prepare documents")).to_be_visible()
    page.locator("summary", has_text="Page layout").click()
    page.get_by_role("combobox", name="Text size").select_option("14")
    page.get_by_label("Repeated header").fill("Sunday morning")
    page.get_by_role("combobox", name="File type").select_option("docx")
    page.get_by_role("button", name="Update preview", exact=True).click()
    expect(page.frame_locator("iframe").get_by_text("Sunday morning")).to_be_visible()
    for width in [320, 390, 768, 1280]:
        page.set_viewport_size(dict(width=width, height=880))
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        if folder := os.getenv("DOCUMENT_CHECKS"):
            page.screenshot(path=Path(folder, f"prepare-{width}.png"))
    with page.expect_download() as download:
        page.get_by_role("button", name="Download Word").click()
    assert download.value.suggested_filename.endswith(".docx")
