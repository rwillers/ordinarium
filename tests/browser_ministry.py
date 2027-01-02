import os
from pathlib import Path

from playwright.sync_api import expect
from browser_text_library import planner
from team_helpers import shared
from test_team_ministry import assign, approve_reader, VIEW, ROOT


def test_private_note_stays_out_of_print(planner, app, auth_client, user_factory):
    client, owner = auth_client
    shared(app, owner)
    person = user_factory(email="reader@example.org")
    key = assign(app, client, owner, person, "reader@example.org")
    approve_reader(client)
    page = planner
    page.goto(VIEW)
    expect(page.get_by_text("Approved copy", exact=True)).to_be_visible()
    page.get_by_text("View working draft").click()
    expect(page.get_by_text("Working draft", exact=True)).to_be_visible()
    page.locator("summary", has_text="Add a private note").press("Enter")
    recipient = page.get_by_role("radio", name="Test User · Reader")
    expect(recipient).not_to_be_checked()
    recipient.check()
    page.locator("[name=body]").fill("Stand beside the lectern.")
    page.get_by_role("button", name="Save private note").click()
    note = page.get_by_text("Stand beside the lectern.", exact=True)
    expect(note).to_be_visible()
    expect(page.get_by_text("Working draft", exact=True)).to_be_visible()
    page.get_by_text("View approved copy").click()
    expect(page.get_by_text("Approved copy", exact=True)).to_be_visible()
    for width in (320, 390, 768, 1280):
        page.set_viewport_size({"width": width, "height": 860})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        if folder := os.getenv("MINISTRY_CHECKS"):
            page.screenshot(path=Path(folder, f"ministry-{width}.png"))
    page.emulate_media(media="print")
    expect(note).to_be_hidden()
    page.emulate_media(media="screen")
    client.post(ROOT, data=dict(action="remove", assignment=key))
    with page.expect_response(lambda r: "?access=" in r.url):
        page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    expect(note).to_have_count(0)
