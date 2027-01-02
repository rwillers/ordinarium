from browser_date_review import planner, check_layout
from playwright.sync_api import expect


def test_suggestions(planner):
    page = planner
    page.goto("/services?add=1&date=2027-02-10")
    button = page.get_by_role("button", name="Use Ash Wednesday")
    expect(button).to_be_visible()
    check_layout(page, "ash-creation")
    button.click()
    select = page.locator("#service-rite-select")
    expect(select).to_have_value("special:ash")
    expect(select).to_be_focused()
    page.locator("#service-date-input").fill("2027-02-11")
    expect(select).not_to_have_value("special:ash")
    expect(button).to_be_hidden()
