from playwright.sync_api import expect
from browser_date_review import planner, check_layout
from team_helpers import shared


def test_team_review(planner, app, auth_client):
    page = planner
    shared(app, auth_client[1])
    page.goto("/service/911/approval")
    check_layout(page, "team-approval")
    for checkbox in page.locator("[name=accepted]").all():
        checkbox.check()
    page.get_by_role("button", name="Submit for review").click()
    page.locator("[name=self_approval]").check()
    page.get_by_role("button", name="Approve this copy").click()
    expect(page.get_by_text("Self-approved", exact=False)).to_be_visible()
    check_layout(page, "team-approved")
    page.get_by_role("button", name="Publish a fixed link").click()
    expect(page.get_by_role("heading", name="Manage links")).to_be_visible()
    expect(page.get_by_role("link", name="Open link")).to_be_visible()


def test_change_edition_before_submission(planner, app, auth_client):
    page = planner
    shared(app, auth_client[1])
    page.goto("/service/911/approval")
    page.locator("[name=audience]").select_option("reader")
    for checkbox in page.locator("[name=accepted]").all():
        checkbox.check()
    page.get_by_role("button", name="Submit for review").click()
    expect(page.locator("[name=audience]")).to_have_value("reader")
    expect(
        page.get_by_text("Preview updated for your choices.", exact=False)
    ).to_be_visible()
    expect(page.locator("#text")).to_be_visible()
    check_layout(page, "rem2-preview")
    for checkbox in page.locator("[name=accepted]").all():
        checkbox.check()
    page.get_by_role("button", name="Submit for review").click()
    expect(page.get_by_role("heading", name="Reader", exact=True)).to_be_visible()
    expect(page.get_by_text("Assigned readers see", exact=False)).to_be_visible()


def test_approval_actions_follow_team_and_link(planner, app, auth_client, user_factory):
    from ordinarium.db import get_database_gateway
    from team_helpers import member
    from test_team_approval import PATH, publish, submit

    client, owner = auth_client
    parish = shared(app, owner)
    first = submit(client)
    client.post(first, data=dict(action="approve", self_approval="yes"))
    publish(client, first, "continuing")
    with app.app_context():
        get_database_gateway().execute(
            "update services set revision=revision+1 where id=911"
        )
    second = submit(client)
    client.post(second, data=dict(action="approve", self_approval="yes"))
    page = planner
    page.goto(second)
    page.locator("summary", has_text="Continuing link").click()
    page.get_by_role("button", name="Update continuing link").click()
    expect(page.get_by_role("heading", name="Manage links")).to_be_visible()
    page.goto(first)
    expect(page.locator("[value=advance]")).to_have_count(0)
    newer = page.get_by_role("link", name="newer copy")
    newer.evaluate("el=>el.scrollIntoView({block:'center'})")
    check_layout(page, "rem2-link")
    newer.click()
    expect(page.get_by_text("The continuing link points to this copy.")).to_be_visible()

    member(app, parish, user_factory("team-editor@example.org"))
    page.goto(PATH)
    expect(page.locator("[value=submit]")).to_have_count(0)
    grant = page.get_by_role("link", name="grant an editor approval rights")
    grant.evaluate("el=>el.scrollIntoView({block:'center'})")
    check_layout(page, "rem2-delegate")
    grant.click()
    expect(page.get_by_role("heading", name="Manage team")).to_be_visible()
