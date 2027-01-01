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


def test_reader_and_bulletin(planner):
    page = planner
    page.goto("/service/101/documents")
    page.get_by_role("combobox", name="Edition").select_option("reader")
    page.get_by_role("button", name="Update preview", exact=True).click()
    page.get_by_role("checkbox", name="Psalm", exact=True).uncheck()
    page.get_by_role("button", name="Update preview", exact=True).click()
    expect(
        page.frame_locator("iframe").get_by_role("heading", name="Psalm")
    ).to_have_count(0)
    page.get_by_role("combobox", name="Edition").select_option("bulletin")
    page.get_by_role("button", name="Update preview", exact=True).click()
    expect(page.frame_locator("iframe").get_by_text("Parish supper")).to_have_count(0)
    page.locator("summary", has_text="Choose content").click()
    page.get_by_role("checkbox", name="Dinner · Local text").check()
    page.get_by_role("button", name="Update preview", exact=True).click()
    expect(page.frame_locator("iframe").get_by_text("Parish supper")).to_be_visible()
    page.get_by_role("button", name="Prepare a fixed link for this edition").click()
    page.locator("summary", has_text="Preview ·").click()
    expect(page.locator("#text")).to_contain_text("Parish supper")
    for width in [320, 390, 768, 1280]:
        page.set_viewport_size(dict(width=width, height=880))
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        if folder := os.getenv("DOCUMENT_CHECKS"):
            page.screenshot(path=Path(folder, f"edition-{width}.png"))


def test_version_change_keeps_chosen_audience(planner, auth_client):
    client, _ = auth_client
    assert (
        client.post(
            "/service/102/history",
            data=dict(action="name", label="Before changes", revision=0),
        ).status_code
        == 302
    )
    page = planner
    page.goto("/service/102/publish")
    version = page.locator("select[name=version]")
    audience = page.locator("select[name=audience]")
    publish = page.get_by_role("button", name="Publish fixed version")
    audience.select_option("bulletin")
    version.select_option(index=1)
    version.select_option(index=0)
    expect(publish).to_be_disabled()
    version.select_option(index=1)
    page.get_by_role("button", name="Load version").click()
    expect(audience).to_have_value("bulletin")
    expect(publish).to_be_enabled()
