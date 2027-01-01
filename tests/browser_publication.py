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


def test_manage_live_link(planner, auth_client, service_factory):
    page = planner
    client, owner = auth_client
    service_factory(owner, 810, service_date="2026-01-04", rite="Renewed Ancient Text")
    token = client.post("/service/810/share").json["share_uuid"]
    page.goto("/service/810/links")
    page.get_by_text("Link name, password and expiry", exact=True).press("Enter")
    page.get_by_label("Private name").fill("Choir")
    page.locator("input[name=password]").fill("choir entry")
    check_layout(page, "settings")
    page.get_by_role("button", name="Save link settings").click()
    expect(page.get_by_role("heading", name="Choir")).to_be_visible()
    page.get_by_text("QR code", exact=True).press("Enter")
    page.wait_for_function("document.querySelector('article img').naturalWidth>0")
    check_layout(page, "manage")
    page.emulate_media(color_scheme="dark")
    check_layout(page, "manage-dark")
    page.goto("/share/" + token)
    page.get_by_label("Link password").fill("wrong")
    page.get_by_role("button", name="Open service").click()
    expect(page.get_by_role("alert").first).to_contain_text("didn’t match")
    check_layout(page, "unlock")
    page.get_by_label("Link password").fill("choir entry")
    page.get_by_role("button", name="Open service").click()
    expect(page.locator(".publication-status")).to_contain_text("Live")
