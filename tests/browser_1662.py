"""Use the planner's real preview, save, and history endpoints in Chromium."""

import os
from pathlib import Path

from playwright.sync_api import expect
from browser_date_review import planner
from test_placements import AST, RAT, OPENING

PATH = "/service/667"
EXHORTATION = "text:1275:exhortation"


def _plan(page, auth_client, service_factory, rite=AST):
    service_factory(
        auth_client[1],
        667,
        rite=rite,
        title="Sunday Eucharist",
        service_date="2027-03-07",
    )
    page.goto(PATH)
    return page.locator("[data-plan-preset-select]"), page.locator("#order-review")


def _layout(page, dialog, label):
    for width in (320, 390, 768, 1280):
        page.set_viewport_size({"width": width, "height": 850})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert dialog.evaluate(
            """d => d.scrollWidth <= d.clientWidth &&
            d.scrollHeight <= d.clientHeight && [...d.querySelectorAll('.order-scroll, fieldset')].every(
            e => e.scrollWidth <= e.clientWidth)"""
        )
        if folder := os.environ.get("ORDINARIUM_SCREENSHOTS"):
            page.screenshot(path=Path(folder, f"{label}-{width}.png"))


def test_1662_review_history_and_switch_back(planner, auth_client, service_factory):
    page = planner
    selector, dialog = _plan(page, auth_client, service_factory)
    apply = dialog.get_by_role("button", name="Apply order")
    opening = page.locator(f'tr[data-plan-token="{OPENING}"]')
    exhortation = page.locator(f'tr[data-plan-token="{EXHORTATION}"]')
    selector.select_option("1662")
    expect(apply).to_be_enabled()
    expect(dialog.locator("h3")).to_be_focused()
    expect(dialog.locator("ol")).to_contain_text("Exhortation")
    expect(dialog.locator("[data-order-omitted]")).to_contain_text("The Peace")
    _layout(page, dialog, "review")
    page.keyboard.press("Escape")
    expect(selector).to_be_focused()
    expect(opening).to_have_count(0)
    expect(page.get_by_role("button", name="Undo", exact=True)).to_be_disabled()

    selector.select_option("1662")
    with page.expect_response(
        lambda r: r.url.endswith("/order-preview")
        and r.request.post_data_json.get("ending") == "remainder"
    ):
        dialog.get_by_role("radio", name="Remainder", exact=False).press("Space")
    expect(apply).to_be_enabled()
    with page.expect_navigation():
        apply.press("Enter")
    expect(opening).to_be_visible()
    expect(exhortation).to_be_visible()
    page.get_by_role("button", name="Undo", exact=True).press("Enter")
    expect(exhortation).to_have_count(0)
    page.get_by_role("button", name="Redo", exact=True).press("Enter")
    expect(exhortation).to_be_visible()

    selector.select_option("1662")
    expect(dialog.locator("[value=remainder]")).to_be_checked()
    expect(apply).to_be_disabled()
    dialog.get_by_role("button", name="Cancel").click()
    selector.select_option("default")
    expect(apply).to_be_enabled()
    expect(dialog.locator("fieldset")).to_be_hidden()
    with page.expect_navigation():
        apply.click()
    expect(exhortation).to_have_count(0)
    expect(opening).to_have_count(0)


def test_1662_flush_pending_edits_and_reject_stale_plan(
    planner, auth_client, service_factory
):
    page = planner
    selector, dialog = _plan(page, auth_client, service_factory)
    checkbox = page.locator('[data-plan-token="text:1278"] input[type=checkbox]')
    with page.expect_response(lambda r: r.url.endswith("/order-preview")) as preview:
        checkbox.uncheck()
        selector.select_option("1662")
    assert preview.value.request.post_data_json["revision"] == 1
    response = auth_client[0].patch(PATH, data=dict(autosave="1", disabled=""))
    assert response.status_code == 200
    dialog.get_by_role("button", name="Apply order").press("Enter")
    expect(dialog.get_by_role("alert")).to_be_visible()
    _layout(page, dialog, "conflict")
    with page.expect_navigation():
        dialog.get_by_role("button", name="Reload plan").click()
    expect(checkbox).to_be_checked()
    expect(page.locator(f'[data-plan-token="{OPENING}"]')).to_have_count(0)


def test_1662_is_absent_from_renewed_ancient(planner, auth_client, service_factory):
    selector, dialog = _plan(planner, auth_client, service_factory, RAT)
    expect(selector.locator("option")).to_have_count(3)
    expect(selector.locator('[value="1662"]')).to_have_count(0)
    expect(dialog).to_have_count(0)


def test_1662_unsafe_wording_cannot_be_applied(
    planner, app, auth_client, service_factory
):
    from ordinarium.text_overrides import upsert_user_text_override

    with app.app_context():
        upsert_user_text_override(auth_client[1], 1283, "Private wording")
    selector, dialog = _plan(planner, auth_client, service_factory)
    selector.select_option("1662")
    expect(dialog.get_by_role("alert")).to_contain_text("Lord’s Prayer")
    expect(dialog).not_to_contain_text("Private wording")
    expect(dialog.get_by_role("button", name="Apply order")).to_be_disabled()
    _layout(planner, dialog, "wording")


def test_1662_options_follow_their_section(planner, auth_client, service_factory):
    from test_1662_text import service

    service(
        service_factory,
        auth_client[1],
        667,
        {"order1662.ending": "remainder", "law.form": "decalogue"},
    )
    page = planner
    page.goto(PATH)
    modal = page.locator("#service-option-modal")
    memorial = modal.locator("#service-option-input-consecration-memorial_form")

    def options(token):
        page.locator(
            f'[data-plan-token="text:{token}"] [data-service-option-edit]'
        ).press("Enter")

    options(1282)
    expect(modal).to_be_visible()
    expect(memorial).to_have_count(0)
    modal.get_by_role("button", name="Cancel").click()
    options(1288)
    expect(modal.locator("#service-option-input-post_communion-form")).to_have_count(0)
    memorial.select_option("alternate_acclamation")
    expect(modal.locator("#service-option-preview-content")).to_contain_text(
        "Therefore we proclaim"
    )
    modal.get_by_role("button", name="Save").click()
    expect(modal).not_to_be_visible()
    expect(page.locator("[data-law-title]")).to_have_text("The Decalogue")
    options(1264)
    modal.locator("#service-option-input-law-form").select_option("summary")
    modal.get_by_role("button", name="Save").click()
    expect(page.locator("[data-law-title]")).to_have_text("The Summary of the Law")
    page.reload()
    expect(page.locator("[data-law-title]")).to_have_text("The Summary of the Law")
    options(1288)
    expect(memorial).to_have_value("alternate_acclamation")
