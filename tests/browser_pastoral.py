from browser_special import open_plan, save, planner, capture
from playwright.sync_api import expect
import pytest


@pytest.mark.parametrize(
    "slug,title,key,value,person",
    [
        ("burial", "Burial of the Dead", "age", "child", "deceased"),
        ("marriage", "Holy Matrimony", "rings", "none", "bride"),
        ("baptism", "Holy Baptism", "candidates", "both", "children"),
        ("confirmation", "Confirmation", "order", "combined", "confirmands"),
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


def test_change_groups(planner, auth_client, service_factory):
    page = planner
    trigger, settings = open_plan(
        page,
        auth_client[1],
        service_factory,
        "baptism",
        "2027-05-09",
        "Holy Baptism",
        "Easter",
    )
    candidates = settings.locator('[name="special.baptism_candidates"]')
    name = settings.locator('[name="special.person_children"]')
    display = settings.locator('[name="special.include_names"]')
    for mode in ("both", "adults", "both"):
        settings.get_by_text("At the font", exact=True).click()
        candidates.select_option(mode)
        expect(settings.locator("[type=submit]")).to_be_enabled()
        settings.get_by_text("Participants", exact=True).click()
        if mode == "adults":
            expect(name).to_be_hidden()
            expect(display).to_have_value("omit")
        elif name.input_value():
            expect(name).to_have_value("Sample Child")
            expect(display).to_have_value("omit")
            return
        else:
            name.fill("Sample Child")
            display.select_option("show")
        save(page, settings)
        trigger.click()
    pytest.fail("The participant was lost")
