"""Keyboard and responsive checks for the two prayer placements."""

from playwright.sync_api import expect
from browser_date_review import planner, check_layout
from test_placement_rendering import _create, OPENING, PRAYER, LABEL, TITLE


def test_worship_and_bulletin_navigation(planner, auth_client, service_factory):
    page = planner
    _create(service_factory, auth_client[1], 861, [OPENING, PRAYER])
    page.add_init_script(
        "Object.defineProperty(document, 'fullscreenEnabled', {value:false})"
    )
    page.goto("/service/861/view")
    page.get_by_role("button", name="Celebrate").press("Enter")
    page.locator("[data-sections]").press("Enter")
    menu = page.locator("[data-section-list]")
    expect(menu.get_by_role("button", name=LABEL, exact=True)).to_be_visible()
    check_layout(page, "placement-navigation")
    menu.get_by_role("button", name=TITLE, exact=True).press("Enter")
    expect(page.locator(f'[data-reader-token="{PRAYER}#1"] h3')).to_be_focused()
    page.goto("/service/861/documents")
    page.get_by_role("combobox", name="Edition").select_option("bulletin")
    page.get_by_role("button", name="Update preview", exact=True).press("Enter")
    page.locator("summary", has_text="Choose content").press("Enter")
    opening = page.get_by_role("checkbox", name=LABEL, exact=True)
    opening.press("Space")
    expect(opening).not_to_be_checked()
    expect(page.get_by_role("checkbox", name=TITLE, exact=True)).to_be_checked()
    check_layout(page, "placement-bulletin")


def test_mobile_variant_choice_survives_separately(
    planner, auth_client, service_factory
):
    import json

    page = planner
    service_factory(
        auth_client[1],
        862,
        rite="Anglican Standard Text",
        service_date="2027-03-07",
        text_order=json.dumps([OPENING, PRAYER]),
    )
    page.goto("/service/862/view")
    opening = page.locator(f'[data-reader-token="{OPENING}#1"]')
    later = page.locator(f'[data-reader-token="{PRAYER}#1"]')
    opening.get_by_role("button", name="Show item 2").click()
    expect(opening.locator('[aria-current="true"]')).to_have_attribute(
        "aria-label", "Show item 2"
    )
    page.reload()
    expect(opening.locator('[aria-current="true"]')).to_have_attribute(
        "aria-label", "Show item 2"
    )
    expect(later.locator('[aria-current="true"]')).to_have_attribute(
        "aria-label", "Show item 1"
    )
