# Phase 5 · Parish collaboration

[Review and publication on mobile](screenshots/ord5-approval-ux-phone.png) · Change the edition before submitting. Check the updated preview, then submit. When only the owner can approve, have another editor submit. After advancing a continuing link, open the earlier copy and follow the link to the current edition.

## Start a parish plan

In Settings, create a parish under Parish defaults or open an existing parish under Parish workspaces. Use **Manage team** to invite planners who already have Ordinarium accounts. They accept in Settings. Choosing parish defaults alone never grants team access.

In **Services**, open the workspace menu and choose the parish. Select **New service** or **Copy from Personal**. Check the preview, including any custom wording. The new plan belongs to the parish and the source stays in Personal. Open **Team** to discuss individual sections, request review, assign participants and prepare music.

## What to verify together

Use a test parish and a second parish, with separate accounts for an owner, an editor, a viewer and a musician. Use test content and a disposable plan. Keep the original [Phase 4 device checklist](phase4-verification.md) open for the same session.

| Workflow | Expected result |
| --- | --- |
| [Workspace permissions](screenshots/ord5-team.png) | Switching workspaces leaves the defaults preference alone. An invitation requires acceptance. Transfer requires the new owner's consent. The only owner cannot delete their account. |
| [Shared planning](screenshots/ord5-shared.png) | Set a Lenten date and check the observance. Copy a template, an element and wording. Undo and redo the wording change. Withdraw access while an editor has Plan open. Further saves must fail. |
| [Discussion](screenshots/ord5-discussion.png) | Invite a viewer to reply. Mention them and follow the alert from Services. Move the section, then remove it. History retains the discussion and identifies the writer. |
| [Approval](screenshots/ord5-approval.png) | Have a different authorized person approve a bulletin. Publish a fixed link and a continuing link. Edit the draft. Both links retain the approved wording until the publisher explicitly advances the continuing link. The fixed QR stays on the original. |
| [Ministry views](screenshots/ord5-ministry.png) | Accept a single assignment from Services. Check the recipient can open only that view. Add a private note. Check a second participant, print preview, Word, PDF, offline copy and public link for unintended disclosure. |
| [Participants](screenshots/ord5-participants.png) | Start with a local vacancy. On a permitted test connection, request and accept delegation, choose a service type and plan, check the roster and match an existing local assignment. Stop sharing and verify the match disappears. No invitation or schedule is written to Planning Center. |
| [Music](screenshots/ord5-music.png) | Put a hymn after the first lesson. Choose which editions may include its details. Reorder the lesson, add a private rehearsal cue and compare the musician view with the fixed bulletin. Undoing a removal restores song details only. |

[Private recipients and approved copies](screenshots/ord5-privacy-phone.png) · Assign two people with matching names and roles. Verify each note or cue requires a choice and reaches only its intended recipient. Approve a reader copy and edit the draft. Open the reader view, switch to the draft, then return to the unchanged approved copy.

## Deployment and verification notes

Apply SQLite migrations 051–057 or D1 migrations 0014–0020 in sequence with the corresponding changes. Retain the existing data and a pre-deployment backup. The migrations are additive. For rollback, keep the tables and revert the application to a compatible release. An older release cannot manage workspace permissions. Review active public links separately if distribution needs to stop.

Shared plans use a separate non-login storage identity per service. No member credentials or personal history are transferred. Membership is checked independently of the preferred parish. Workspace removal closes online access. It cannot recall a document or an offline copy already saved.

Automated tests use synthetic participants and simulated Planning Center responses. Run the regular pytest suite plus the opt-in browser tests for workspace, team services, discussion, approval, ministry, participants and music with Playwright and Chromium. Check SQLite and the D1 gateway fixture. Real-device testing and a consented Planning Center check remain for combined acceptance.

### [Editor permissions](screenshots/ord5-role-ux-phone.png)

Invite an editor and select all three additional permissions. Change the role to Viewer before saving. Verify the additional permissions are unavailable, and save. Reopen the member as an editor and check that no old permissions return.
