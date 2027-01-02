from playwright.sync_api import expect
from browser_date_review import planner, check_layout
from team_helpers import shared


def test_shared_plan(planner, app, auth_client):
    page = planner
    pid = shared(app, auth_client[1])
    page.goto("/workspaces/" + pid)
    check_layout(page, "parish")
    page.get_by_role("link", name="New service").click()
    page.locator("[name=day]").fill("2027-03-07")
    page.locator("[name=title]").fill("Parish Eucharist")
    check_layout(page, "team-new")
    page.get_by_role("button", name="Create service").click()
    expect(page.locator(".team-breadcrumb")).to_contain_text("St Mark’s")
    check_layout(page, "shared-plan")
    page.locator(".team-breadcrumb").get_by_text("Team", exact=True).click()
    check_layout(page, "team")
    page.get_by_role("link", name="View liturgy", exact=True).first.click()
    expect(page.locator("#text")).to_be_visible()
