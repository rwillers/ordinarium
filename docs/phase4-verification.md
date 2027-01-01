# Phase 4 · Prepare for worship and distribution

Start in Services → Plan. Use View for worship and Actions for sharing and documents. Apply the service editions migration with the publication change (SQLite 050 or D1 0013). Existing shared URLs remain live.

| Change | Review and regression checks |
| --- | --- |
| [Celebrate](screenshots/celebrate.png) | Enter and exit from View. Navigate by section, return to a saved position and check the fallback when browser features are unavailable. Scripture preview tests use synthetic data. |
| Appearance | Check both rites, phone widths, zoom, dark and warm themes, focus, and blocked storage. Hiding directions must leave responses visible. |
| Share and publish | Compare a live link with a fixed copy of a named version after editing the plan. The live timestamp records when the change was detected. |
| [Saved services](screenshots/saved-services.png) | Save explicitly, check reference-only readings and expiry, extend in another tab, interrupt an update and restart Chromium with the server stopped. Reopen Celebrate, navigate and sign out after reconnecting. |
| Manage links | Test password changes, expiry across a clock change, revocation and replacement. Decode the QR image and compare its URL with the intended public link. |
| Prepare documents | Check preference priority, branding, page sizes and both download paths. A plan with every section disabled returns to review. |
| [Editions](screenshots/edition.png) | Check five audiences in both rites. Compare fixed links with re-exports after editing. Inspect the 10 PDFs and 10 Word files rendered in LibreOffice for empty pages, clipped text and unintended private material. |

## Device checks still open

1. In iPad Safari, the iPad Home Screen app and Android Chrome, save a test service separately in each environment. Check the displayed edition and expiry.
2. Enable airplane mode, close the browser or app completely and reopen it. Open Saved services → Celebrate. Navigate sections, rotate the tablet and check position recovery. Verify VoiceOver navigation on iPad and wake lock where supported.
3. Reconnect and update the copy. Remove it and repeat after sign-out. Confirm that another account cannot open it.
4. Scan a printed QR with a phone camera. Confirm the fixed edition opens without an owner session and the old code stops working after revocation.
