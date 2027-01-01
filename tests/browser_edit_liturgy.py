"""Run with the Playwright setup from browser_service_editor.py."""

from playwright.sync_api import expect
from browser_pco_schedule import local_page


def test_edit_liturgy_in_context(app, auth_client, service_factory):
    client, owner = auth_client
    service_factory(
        owner, 101, service_date="2027-03-07", title="The Fourth Sunday in Lent"
    )
    for body in ["First announcement", "Second announcement"]:
        assert client.post(
            "/service/101/custom-element",
            data=dict(title="Notices", text=body, autosave=1),
        ).json["ok"]
    with local_page(app, client) as (page, url):
        page.goto(url + "/service/101/edit-liturgy")
        reading = page.get_by_role("button", name="Change reading").first
        expect(reading).to_be_visible()
        for width in [1280, 768, 390, 320]:
            page.set_viewport_size(dict(width=width, height=850))
            reading.evaluate("el=>el.scrollIntoView({block:'center'})")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        reading.press("Enter")
        dialog = page.get_by_role("dialog")
        expect(dialog).to_be_visible()
        dialog.get_by_text("Read the rubric", exact=True).press("Enter")
        expect(dialog.locator("cite")).to_contain_text("Book of Common Prayer (2019)")
        expect(dialog.locator("blockquote")).to_contain_text("One or more Lessons")
        page.keyboard.press("Escape")
        expect(reading).to_be_focused()
        reading.press("Enter")
        dialog.locator("[data-reading-choice]").select_option("custom")
        dialog.locator("[data-legacy-lesson-custom-input]").fill("John 3:16")
        dialog.get_by_role("button", name="Save", exact=True).click()
        expect(reading.locator("xpath=../..")).to_contain_text("John 3:16")
        expect(reading).to_be_focused()
        notices = page.locator("#editable-liturgy .text-element-custom")
        second = notices.filter(has_text="Second announcement")
        token = second.get_attribute("data-edit-token")
        item = notices.locator("xpath=self::*[@data-edit-token='" + token + "']")
        edit = item.get_by_role("button")
        edit.evaluate("el=>el.scrollIntoView({block:'center'})")
        top = edit.bounding_box()["y"]
        edit.press("Enter")
        expect(dialog.locator("textarea")).to_have_value("Second announcement")
        page.route(
            "**/custom-element",
            lambda route: route.fulfill(
                status=503, json=dict(error="Temporary failure")
            ),
        )
        dialog.locator("textarea").fill("New announcement")
        page.keyboard.press("Escape")
        retry = dialog.get_by_role("button", name="Retry save")
        expect(retry).to_be_visible()
        page.unroute("**/custom-element")
        retry.click()
        expect(dialog.get_by_role("status")).to_have_text("Saved")
        page.keyboard.press("Escape")
        expect(item).to_contain_text("New announcement")
        expect(edit).to_be_focused()
        assert abs(edit.bounding_box()["y"] - top) < 5
        expect(notices.filter(has_text="First announcement")).to_have_count(1)
        page.get_by_role("button", name="Undo", exact=True).click()
        expect(item).to_contain_text("Second announcement")
        edit.press("Enter")
        assert client.post(
            "/service/101/custom-element",
            data=dict(title="Other tab", text="Changed", autosave=1),
        ).json["ok"]
        dialog.locator("textarea").fill("Keep this draft")
        page.keyboard.press("Escape")
        expect(dialog.get_by_role("link", name="Reload latest")).to_be_visible()
        expect(dialog.locator("textarea")).to_have_value("Keep this draft")


def test_omit_additional_reading(app, auth_client, service_factory):
    from ordinarium.reading_choices import available_choices

    client, owner = auth_client
    service_factory(
        owner, 110, service_date="2027-03-21", observance_handle="PalmSunday"
    )
    with app.app_context():
        appointment = available_choices("2027-03-21", "PalmSunday")[
            "procession_gospel"
        ][0]["id"]
    response = client.post(
        "/service/110/lesson-passage",
        data=dict(
            lesson_key="procession_gospel",
            lesson_mode="default",
            appointment_id=appointment,
            source="ESV",
            display="reference",
            portion="long",
        ),
        headers={"Accept": "application/json"},
    )
    assert response.status_code == 200
    with local_page(app, client) as (page, url):
        page.goto(url + "/service/110/edit-liturgy")
        item = page.locator('[data-edit-token="reading:procession_gospel"]')
        item.get_by_role("button").press("Enter", timeout=4000)
        dialog = page.get_by_role("dialog")
        expect(dialog.locator(".rubric-guide p")).to_contain_text("additional passage")
        dialog.locator("[data-reading-choice]").select_option("omit", timeout=4000)
        dialog.get_by_role("button", name="Save", exact=True).click()
        expect(item).to_have_count(0)
        expect(
            page.locator("#editable-liturgy [data-edit-token] h3").first
        ).to_be_focused()
