import os
from pathlib import Path

from playwright.sync_api import expect
from browser_text_library import planner
from test_team_participants import setup_roster, URL


def test_check_roster(planner, app, auth_client, user_factory, monkeypatch):
    post, *_ = setup_roster(app, auth_client, user_factory, monkeypatch)
    post("vacancy", ministry="reader", position="First lesson")
    page = planner
    page.goto(URL)
    page.get_by_role("button", name="Check team").press("Enter")
    item = page.get_by_text("Remote Person · Declined")
    expect(item).to_be_visible()
    for width in (320, 390, 768, 1280):
        page.set_viewport_size({"width": width, "height": 860})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        if folder := os.getenv("MINISTRY_CHECKS"):
            page.screenshot(
                path=Path(folder, f"participants-{width}.png"), full_page=True
            )
    page.emulate_media(media="print")
    expect(item).to_be_hidden()
