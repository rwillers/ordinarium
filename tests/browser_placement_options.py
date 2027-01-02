import json

from playwright.sync_api import expect
from browser_date_review import planner, check_layout
from test_placement_options import OPENING, LATER, SHARED


def test_change_only_opening_prayer(planner, auth_client, service_factory):
    page = planner
    sid = service_factory(
        auth_client[1],
        service_id=6012,
        rite="Anglican Standard Text",
        service_date="2027-03-07",
        text_order=json.dumps([OPENING, LATER]),
        service_option_values={SHARED: "traditional"},
    )
    page.goto(f"/service/{sid}")
    modal = page.locator("#service-option-modal")
    opening = page.locator(f'[data-plan-token="{OPENING}"] [data-service-option-edit]')
    opening.press("Enter")
    field = modal.get_by_role("combobox", name="Opening Lord’s Prayer")
    expect(field).to_have_value("")
    field.select_option("contemporary")
    expect(page.locator("#service-option-preview-content")).to_contain_text(
        "time of trial"
    )
    check_layout(page, "opening-prayer")
    modal.get_by_role("button", name="Save").click()
    expect(modal).not_to_be_visible()
    page.reload()
    opening.press("Enter")
    expect(field).to_have_value("contemporary")
    modal.get_by_role("button", name="Cancel").click()
    page.locator(f'[data-plan-token="{LATER}"] [data-service-option-edit]').press(
        "Enter"
    )
    expect(modal.get_by_role("combobox")).to_have_value("traditional")
