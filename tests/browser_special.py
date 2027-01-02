"""Opt-in special liturgy planner checks. See browser_service_editor.py."""

import os
from pathlib import Path

from playwright.sync_api import expect
from browser_text_library import planner


def capture(page, tag):
    page.evaluate("document.fonts.ready")
    for width in (320, 390, 768, 1280):
        page.set_viewport_size(dict(width=width, height=900))
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        settings = page.locator("#office-settings")
        if settings.is_visible():
            assert settings.evaluate("el=>el.scrollWidth<=el.clientWidth")
            assert settings.locator(".office-groups").evaluate(
                "el=>el.scrollWidth<=el.clientWidth"
            )
        if folder := os.getenv("ORDINARIUM_SCREENSHOTS"):
            page.screenshot(path=Path(folder) / f"{tag}-{width}.png")


def open_plan(page, owner, service_factory, slug, day, title, season):
    service_factory(
        owner,
        307,
        rite="Anglican Standard Text",
        service_date=day,
        title=title,
        season=season,
        service_option_values={"special.rite": slug},
    )
    page.goto("/service/307", timeout=20000)
    expect(page.locator(".plan-row[draggable=true]")).to_have_count(0)
    expect(page.locator(".plan-row input[name=ordinaries]:visible")).to_have_count(0)
    expect(page.locator("[data-plan-preset-select]")).to_have_count(0)
    capture(page, slug + "-plan")
    trigger = page.get_by_role("button", name="Liturgy settings")
    trigger.click()
    return trigger, page.locator("#office-settings")


def save(page, settings):
    with page.expect_navigation():
        settings.get_by_role("button", name="Save changes").click()


def test_ash_settings(planner, auth_client, service_factory):
    page = planner
    trigger, settings = open_plan(
        page,
        auth_client[1],
        service_factory,
        "ash",
        "2027-02-10",
        "Ash Wednesday",
        "Lent",
    )
    expect(page.locator('[data-proper-key="proper_preface"]')).to_have_count(0)
    capture(page, "ash-settings")
    leader = settings.locator('[name="special.leader"]')
    leader.select_option("authorized")
    expect(settings.locator("[data-authorization]")).to_be_visible()
    expect(settings.locator('[name="special.communion"]')).to_be_hidden()
    expect(settings.locator('[name="special.absolution"]')).to_be_hidden()
    settings.locator('[name="special.ashes"]').select_option("no")
    capture(page, "ash-authorized")
    save(page, settings)
    gospel = page.locator('[data-plan-token="special:ash:reading"]')
    expect(gospel.locator("[data-reading-summary]")).to_contain_text("Matthew")
    expect(gospel.locator("[data-service-option-edit]")).to_be_visible()
    expect(page.locator('[data-plan-token="special:ash:pardon"]')).to_have_count(1)
    expect(page.locator('[data-plan-token="special:ash:ashes"]')).to_have_count(0)
    trigger.click()
    expect(leader).to_have_value("authorized")
    page.keyboard.press("Escape")
    expect(trigger).to_be_focused()
    page.get_by_role("button", name="Undo", exact=True).click()
    expect(page.locator('[data-plan-token="special:ash:ashes"]')).to_have_count(1)
    page.get_by_role("link", name="Edit liturgy", exact=True).click()
    trigger.click()
    expect(leader).to_have_value("priest")


def test_palm_settings(planner, auth_client, service_factory):
    page = planner
    trigger, settings = open_plan(
        page,
        auth_client[1],
        service_factory,
        "palm",
        "2027-03-21",
        "Palm Sunday",
        "Holy Week",
    )

    def field(key):
        return settings.locator(f'[name="special.{key}"]')

    expect(page.locator(".extra-reading")).to_have_count(0)
    expect(field("palm_leader")).to_be_hidden()
    capture(page, "palm-settings")
    field("order").select_option("palms")
    expect(field("palm_leader")).to_be_visible()
    expect(settings.locator("summary").last).to_be_hidden()
    field("palm_leader").select_option("lay")
    field("procession").select_option("no")
    expect(field("halt")).to_be_hidden()
    field("order").select_option("eucharist")
    expect(field("procession")).to_be_hidden()
    expect(field("creed")).to_be_hidden()
    field("order").select_option("both")
    field("procession").select_option("yes")
    settings.locator("summary").first.click()
    settings.locator("summary").last.click()
    field("passion").select_option("short")
    field("readers").select_option("parts")
    expect(field("reader")).to_be_hidden()
    field("narrator").fill("Ann Hall")
    field("jesus").fill("Ian Jones")
    field("pilate").fill("Ted Stone")
    field("others").fill("Mary Price")
    capture(page, "palm-parts")
    save(page, settings)
    row = page.locator('[data-plan-token="special:palm:passion"]')
    expect(row.locator("[data-reading-summary]")).to_contain_text("Mark 15")
    expect(row).to_contain_text("Ann Hall")
    expect(row).to_contain_text("Congregation")
    expect(row.locator("[data-service-option-edit]")).to_have_count(0)
    expect(
        page.locator(
            '[data-plan-token="special:palm:procession_gospel"] [data-reading-summary]'
        )
    ).to_contain_text("Mark 11")
    row.scroll_into_view_if_needed()
    capture(page, "palm-roles")
    trigger.click()
    settings.locator("summary").last.click()
    expect(field("narrator")).to_have_value("Ann Hall")
    field("readers").select_option("single")
    field("reader").fill("Kate Brooks")
    save(page, settings)
    expect(row).to_contain_text("Kate Brooks")
    expect(row).not_to_contain_text("Ann Hall")


def test_maundy_settings(planner, auth_client, service_factory):
    page = planner
    trigger, settings = open_plan(
        page,
        auth_client[1],
        service_factory,
        "maundy",
        "2027-03-25",
        "Maundy Thursday",
        "Holy Week",
    )
    settings.locator('[name="special.sentences"]').select_option("yes")
    expect(settings.locator("[data-sentences]")).to_be_visible()
    capture(page, "maundy-settings")
    settings.locator('[name="special.washing"]').select_option("no")
    expect(settings.locator('[name="special.address"]')).to_be_hidden()
    settings.locator('[name="special.linked"]').select_option("yes")
    save(page, settings)
    expect(page.locator("#linked-plans")).to_contain_text("Triduum")
    trigger.click()
    expect(settings.locator('[name="special.washing"]')).to_have_value("no")


def test_friday_settings(planner, auth_client, service_factory):
    page = planner
    for number, slug, day, title in [
        (305, "maundy", "2027-03-25", "Maundy Thursday"),
        (306, "saturday", "2027-03-27", "Holy Saturday"),
    ]:
        service_factory(
            auth_client[1],
            number,
            rite="Anglican Standard Text",
            service_date=day,
            title=title,
            season="Holy Week",
            service_option_values={"special.rite": slug, "special.linked": "yes"},
        )
    trigger, settings = open_plan(
        page,
        auth_client[1],
        service_factory,
        "friday",
        "2027-03-26",
        "Good Friday",
        "Holy Week",
    )

    def field(key):
        return settings.locator(f'[name="special.{key}"]')

    field("reserved").select_option("yes")
    field("linked").select_option("yes")
    capture(page, "friday-settings")
    field("friday_leader").select_option("deacon")
    expect(field("reserved")).to_be_hidden()
    settings.locator("summary").first.click()
    settings.locator("summary").nth(1).click()
    field("readers").select_option("parts")
    field("narrator").fill("Ann Hall")
    field("crowd").select_option("Choir")
    settings.locator("summary").nth(1).click()
    settings.locator("summary").last.click()
    field("anthem_one").select_option("yes")
    save(page, settings)
    expect(page.locator('[data-plan-token="special:friday:passion"]')).to_contain_text(
        "Ann Hall"
    )
    expect(
        page.locator('[data-plan-token="special:friday:distribution"]')
    ).to_have_count(0)
    links = page.locator("#linked-plans a")
    expect(links).to_have_count(2)
    expect(links.first).to_contain_text("Thursday, March 25, 2027")
    capture(page, "triduum-linked")
    page.get_by_role("button", name="Undo", exact=True).click()
    expect(links).to_have_count(0)
    page.get_by_role("button", name="Redo", exact=True).click()
    expect(links).to_have_count(2)
    links.last.click()
    expect(page.locator("#plan-observance-display")).to_contain_text("Holy Saturday")


def test_saturday_settings(planner, auth_client, service_factory):
    page = planner
    trigger, settings = open_plan(
        page,
        auth_client[1],
        service_factory,
        "saturday",
        "2027-03-27",
        "Holy Saturday",
        "Holy Week",
    )
    settings.locator('[name="special.saturday_psalm"]').select_option("31:1-6")
    settings.locator('[name="special.homily"]').select_option("yes")
    capture(page, "saturday-settings")
    save(page, settings)
    expect(
        page.locator("[data-reading-summary]").filter(has_text="Psalm 31:1")
    ).to_have_count(1)
    expect(
        page.locator(
            '[data-plan-token="special:saturday:reading"] [data-service-option-edit]'
        )
    ).to_be_visible()
    trigger.click()
    expect(settings.locator('[name="special.homily"]')).to_have_value("yes")


def test_vigil_settings(planner, auth_client, service_factory):
    page = planner
    trigger, settings = open_plan(
        page,
        auth_client[1],
        service_factory,
        "vigil",
        "2027-03-27",
        "The Great Vigil of Easter",
        "Easter",
    )

    def field(name):
        return settings.locator(f'[name="special.{name}"]')

    def check(number):
        return settings.locator(f'[data-number="{number}"] input')

    def part(index):
        settings.locator("summary").nth(index).click()

    expect(page.locator(".extra-reading, [data-lesson-kind]")).to_have_count(0)
    expect(field("studs")).to_be_hidden()
    field("mark").select_option("yes")
    expect(field("studs")).to_be_visible()
    field("vigil_leader").select_option("authorized")
    expect(settings.locator("[data-authorization]")).to_be_visible()
    part(3)
    expect(field("vigil_blessing")).to_be_hidden()
    field("vigil_reserved").select_option("yes")
    part(0)
    field("vigil_leader").select_option("bishop")
    capture(page, "vigil-light")
    part(1)
    expect(check(5)).to_be_disabled()
    expect(field("lessons")).to_have_value("1,5,9")
    expect(field("response_2")).to_be_hidden()
    expect(field("alternate")).to_be_hidden()
    capture(page, "vigil-lessons")
    settings.locator("[data-add-lesson]").click()
    expect(check(2)).to_be_focused()
    check(9).uncheck()
    settings.get_by_role("button", name="Save changes").click()
    expect(settings.locator("[data-lesson-count]")).to_contain_text("at least three")
    check(12).check()
    field("alternate").select_option("yes")
    field("response_1").select_option("2")
    settings.locator('[data-number="5"] [data-move="-1"]').press("Enter")
    expect(field("lessons")).to_have_value("5,1,12")
    part(2)
    field("initiation").select_option("combined")
    field("initiation_position").select_option("sermon")
    field("candidates").select_option("both")
    expect(field("confirmation").locator('[value="none"]')).to_be_disabled()
    field("reception").select_option("yes")
    field("confirmation").select_option("none")
    capture(page, "vigil-initiation")
    save(page, settings)
    rows = page.locator('[data-plan-token^="special:vigil:lesson_"]')
    expect(rows).to_have_count(3)
    expect(rows.first).to_contain_text("Exodus")
    expect(
        page.locator(
            '[data-plan-token="special:vigil:vigil_gospel"] [data-reading-summary]'
        )
    ).to_be_visible()
    trigger.click()
    part(1)
    expect(field("lessons")).to_have_value("5,1,12")
    expect(field("response_1")).to_have_value("2")
    part(2)
    expect(field("initiation")).to_have_value("combined")
    page.keyboard.press("Escape")
    page.get_by_role("button", name="Undo", exact=True).click()
    expect(rows.first).to_contain_text("Genesis")
