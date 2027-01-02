from flask import url_for
from playwright.sync_api import expect
from browser_date_review import planner, check_layout
from team_helpers import shared, member


def test_discussion_keyboard(planner, app, auth_client, user_factory):
    page = planner
    parish = shared(app, auth_client[1])
    member(app, parish, user_factory("reader@example.org", first_name="Jane"), "viewer")
    with app.test_request_context():
        path = url_for("main.team_plan", service_id=911)
    page.goto(path)
    trigger = page.locator("a[data-discuss]").first
    trigger.focus()
    page.keyboard.press("Enter")
    panel = page.locator("#thread-panel")
    expect(panel.locator("h2")).to_be_focused()
    panel.locator("textarea").fill("Could we sing a hymn after the Gospel?")
    panel.locator("button[type=submit]").click()
    expect(panel.locator("article")).to_have_count(1)
    page.set_viewport_size({"width": 320, "height": 640})
    assert panel.evaluate("el=>el.scrollWidth<=el.clientWidth")
    check_layout(page, "team-discussion")
    page.keyboard.press("Escape")
    expect(trigger).to_be_focused()
    expect(trigger).to_have_text("1 comment")
