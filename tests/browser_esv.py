"""Only use invented fixtures in browser automation."""

import os
from pathlib import Path
from browser_text_library import planner
from playwright.sync_api import expect


def test_esv_preview(planner, app, monkeypatch):
    page = planner
    app.config.update(ESV_PREVIEWS_ENABLED=True, WEB_DISABLED=True)
    monkeypatch.setattr(
        "ordinarium.esv_preview.fetch_esv_preview",
        lambda *args: "[3] Example preview.\n[4] Sample <em>plain text</em>. (ESV)",
    )
    page.goto("/service/101")
    page.locator('[data-lesson-kind="lesson_1"] [data-service-option-edit]').click()
    panel = page.locator(".esv-preview")
    button = panel.locator("button")
    expect(page.locator(".reading-picker")).not_to_contain_text("AI tools")
    button.click()
    expect(panel.locator(".esv-text")).to_contain_text(
        "Sample <em>plain text</em>. (ESV)"
    )
    expect(panel.get_by_role("link", name="Copyright")).to_have_attribute(
        "href", "/copyright"
    )
    expect(panel.locator("em")).to_have_count(0)
    expect(page.locator("[data-reading-source] option[value=WEB]")).to_have_count(0)
    for width in (1280, 768, 390, 320):
        page.set_viewport_size(dict(width=width, height=840))
        panel.evaluate("node => node.scrollIntoView({block:'center'})")
        assert page.get_by_role("dialog").evaluate(
            "node=>node.scrollWidth <= node.clientWidth"
        )
        if output := os.getenv("ESV_FIXTURE_SHOTS"):
            page.screenshot(path=Path(output) / f"esv-fixture-{width}.png")
    page.locator("[data-reading-portion]").select_option("long")
    expect(panel.locator(".esv-text")).to_be_empty()
    button.click()
    expect(panel.locator(".esv-text")).to_contain_text("Sample")
    page.keyboard.press("Escape")
    expect(panel.locator(".esv-text")).to_be_empty()
