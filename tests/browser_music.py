import os
from pathlib import Path
from playwright.sync_api import expect
from browser_text_library import planner
from team_helpers import shared


def test_music_in_team_plan(planner, app, auth_client):
    client, owner = auth_client
    shared(app, owner)
    with app.test_request_context():
        from flask import url_for

        route = url_for("main.team_plan", service_id=911)
    page = planner
    page.goto(route + "#music")
    page.locator("#music summary", has_text="Add music").press("Enter")
    page.locator("#music select[name=section]").select_option("text:75")
    page.locator("#music input[name=title]").fill("Evening Song")
    page.locator("#music input[name=musician]").check()
    for width in (320, 390, 768, 1280):
        page.set_viewport_size({"width": width, "height": 940})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        if folder := os.getenv("MINISTRY_CHECKS"):
            page.evaluate("window.scrollTo(0, 0)")
            page.screenshot(full_page=True, path=Path(folder, f"music-{width}.png"))
    page.locator("#music button[value=add]").click()
    expect(page.locator("#music h3")).to_contain_text("Evening Song")
