"""Run with the local-only Playwright fixture from browser_date_review."""

from playwright.sync_api import expect
from browser_date_review import planner, check_layout


def test_publish_with_keyboard(planner, auth_client, service_factory):
    page = planner
    _, owner = auth_client
    service_factory(owner, 810, service_date="2027-03-07")
    page.goto("/service/810")
    page.get_by_role("button", name="Service actions").press("Enter")
    page.get_by_role("menuitem", name="Share and publish").press("Enter")
    expect(page.get_by_role("heading", name="Share and publish")).to_be_visible()
    page.locator(".publication summary").first.press("Enter")
    expect(page.locator("#text")).to_contain_text("The Holy Eucharist")
    page.locator(".publication summary").first.press("Enter")
    check_layout(page, "publish")
    page.get_by_role("button", name="Publish fixed version").press("Enter")
    expect(page.get_by_role("button", name="Copy link")).to_be_visible()
    page.get_by_role("link", name="Open link").click()
    expect(page.locator(".publication-status")).to_contain_text("Fixed version")
    check_layout(page, "recipient")
