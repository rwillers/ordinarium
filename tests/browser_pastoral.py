from browser_special import open_plan, save, planner, capture
from playwright.sync_api import expect
import pytest


@pytest.mark.parametrize(
    "slug,title,key,value,person",
    [
        ("burial", "Burial of the Dead", "age", "child", "deceased"),
        ("marriage", "Holy Matrimony", "rings", "none", "bride"),
        ("baptism", "Holy Baptism", "candidates", "both", "children"),
    ],
)
def test_pastoral(
    planner, auth_client, service_factory, slug, title, key, value, person
):
    page = planner
    page.goto("/services?add=1&date=2027-05-09", timeout=30000)
    select = page.locator("#service-rite-select")
    select.select_option("special:" + slug)
    page.locator("#service-date-input").fill("2027-05-10")
    page.wait_for_load_state("networkidle")
    expect(select).to_have_value("special:" + slug)
    trigger, settings = open_plan(
        page, auth_client[1], service_factory, slug, "2027-05-09", title, "Easter"
    )
    submit = settings.locator("[type=submit]")
    expect(submit).to_be_enabled()
    capture(page, slug + "-settings")
    field = settings.locator('[name="special.' + slug + "_" + key + '"]')
    field.evaluate("el=>el.closest('details').open=true")
    field.select_option(value)
    expect(submit).to_be_enabled()
    settings.get_by_text("Participants", exact=True).click()
    name = settings.locator('[name="special.person_' + person + '"]')
    name.fill("Test Person")
    expect(settings.locator('[name="special.include_names"]')).to_have_value("omit")
    name.scroll_into_view_if_needed()
    capture(page, slug + "-people")
    save(page, settings)
    trigger.click()
    settings.get_by_text("Participants", exact=True).click()
    expect(name).to_have_value("Test Person")
    expect(field).to_have_value(value)
