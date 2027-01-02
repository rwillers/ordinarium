from playwright.sync_api import expect
from browser_date_review import planner, check_layout
from test_workspace import EMAIL, setup_parish


def test_workspace_switch_and_invite(planner, app, auth_client, user_factory):
    page = planner
    _, owner = auth_client
    setup_parish(app, owner, user_factory(email=EMAIL))
    page.goto("/services")
    page.locator(".workspace-switch summary").press("Enter")
    check_layout(page, "switch")
    page.get_by_role("link", name="St Mark’s · Owner").press("Enter")
    page.get_by_role("link", name="Manage team").press("Enter")
    page.get_by_label("Email address").fill(EMAIL)
    page.get_by_label("Workspace role").select_option("editor")
    page.get_by_label("Publish services").check()
    check_layout(page, "invite")
    page.set_viewport_size(dict(width=320, height=800))
    assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth")
    page.get_by_role("button", name="Invite to workspace").press("Enter")
    expect(
        page.get_by_text("Editor · Invitation pending · Can publish")
    ).to_be_visible()
    check_layout(page, "team")
    page.goto("/settings#workspaces")
    expect(page.locator("#workspaces")).to_be_visible()
    check_layout(page, "settings-team")


def test_editor_permissions_follow_each_role(planner, app, auth_client, user_factory):
    page = planner
    _, owner = auth_client
    setup_parish(app, owner, user_factory(email=EMAIL))
    page.goto("/workspaces/mark/team")
    invite = page.locator("details:has(input[type=email])")
    invite.get_by_label("Email address").fill(EMAIL)
    grants = invite.get_by_role("checkbox", include_hidden=True)
    expect(grants).to_have_count(3)
    for grant in grants.all():
        expect(grant).to_be_disabled()
        expect(grant).to_be_hidden()
    expect(invite.get_by_text("Choose Editor", exact=False)).to_be_visible()
    check_layout(page, "rem3-viewer")
    invite.get_by_label("Workspace role").select_option("editor")
    for grant in grants.all():
        grant.check()
    check_layout(page, "rem3-editor")
    invite.get_by_role("button", name="Invite to workspace").click()
    member = page.locator("article")
    expect(member).to_contain_text("Can approve · Can publish · Can coordinate")
    page.get_by_text("Invite a team member").click()
    member.get_by_text("Change permissions").press("Enter")
    for grant in member.get_by_role("checkbox").all():
        expect(grant).to_be_enabled()
        expect(grant).to_be_checked()
    expect(invite.get_by_label("Publish services")).to_be_disabled()
    member.get_by_label("Workspace role").select_option("viewer")
    expect(member.get_by_text("Saving as Viewer", exact=False)).to_be_visible()
    for grant in member.get_by_role("checkbox", include_hidden=True).all():
        expect(grant).to_be_disabled()
    assert not member.locator("form").evaluate(
        "f => [...new FormData(f).keys()].some(key => key.startsWith('can_'))"
    )
    page.get_by_text("Invite a team member").click()
    page.evaluate("window.scrollTo(0, 0)")
    check_layout(page, "rem3-change")
    member.get_by_role("button", name="Save permissions").press("Enter")
    expect(member).to_contain_text("Viewer · Invitation pending")
    expect(member).not_to_contain_text("Can ")
