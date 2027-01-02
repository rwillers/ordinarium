import json

from playwright.sync_api import expect
from browser_date_review import planner, check_layout
from test_placements import AST, OPENING, PRAYER


def test_two_independent_rows(planner, auth_client, service_factory):
    page = planner
    service_factory(
        auth_client[1],
        660,
        rite=AST,
        title="Sunday Eucharist",
        service_date="2027-03-07",
        text_order=json.dumps([OPENING, PRAYER]),
    )
    page.goto("/service/660")
    opening = page.locator(f'tr[data-plan-token="{OPENING}"]')
    original = page.locator(f'tr[data-plan-token="{PRAYER}"]')
    expect(opening.locator(".plan-title")).to_contain_text("Opening")
    expect(original.locator(".plan-title")).not_to_contain_text("Opening")
    for row in (opening, original):
        expect(row.locator("small")).not_to_contain_text("```")
    opening.scroll_into_view_if_needed()
    check_layout(page, "placements")
    with page.expect_response(lambda r: r.request.method == "PATCH") as saved:
        opening.locator('input[type="checkbox"]').press("Space")
    assert saved.value.ok
    page.reload()
    expect(opening.locator('input[type="checkbox"]')).not_to_be_checked()
    expect(original.locator('input[type="checkbox"]')).to_be_checked()
