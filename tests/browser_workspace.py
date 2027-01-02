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
    expect(page.get_by_text("Editor · Invitation pending · Can publish")).to_be_visible()
    check_layout(page, "team")
    page.goto("/settings#workspaces")
    expect(page.locator("#workspaces")).to_be_visible()
    check_layout(page, "settings-team")
