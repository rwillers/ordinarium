from playwright.sync_api import expect
from browser_date_review import planner, check_layout
from team_helpers import shared


def test_team_review(planner, app, auth_client):
    page = planner
    shared(app, auth_client[1])
    page.goto("/service/911/approval")
    check_layout(page, "team-approval")
    for checkbox in page.locator("[name=accepted]").all():
        checkbox.check()
    page.get_by_role("button", name="Submit for review").click()
    page.locator("[name=self_approval]").check()
    page.get_by_role("button", name="Approve this copy").click()
    expect(page.get_by_text("Self-approved", exact=False)).to_be_visible()
    check_layout(page, "team-approved")
    page.get_by_role("button", name="Publish a fixed link").click()
    expect(page.get_by_role("heading", name="Manage links")).to_be_visible()
    expect(page.get_by_role("link", name="Open link")).to_be_visible()
