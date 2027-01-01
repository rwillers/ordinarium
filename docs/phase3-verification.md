# Phase 3 · Complete and review the liturgy

Open Plan, choose a lesson and compare its appointed and shorter portions. On services with the WEB pilot, choose World English Bible and Full text. After retirement, use existing selections for that check. Confirm the same portion in the dialog, Edit liturgy, View, a live link and both document formats. Planning Center receives references. [Source policy and import instructions](scripture-sources.md) cover the exact edition and limits.

| Change | Review and regression evidence |
| --- | --- |
| Source policy | Pinned public-domain XML, all-or-nothing verse coverage, 200-verse limit and mocked Crossway failures. The [ESV preview](screenshots/esv-fixture.png) uses synthetic test data. A live preview requires a human owner and the separate Worker credential. |
| [Reading choices](screenshots/reading-picker-mobile.png) | Save, reload, copy and undo, long and short Zechariah, procession Gospel and additional Vigil pairs. Check repeated saves and keyboard focus. |
| [Rendering](screenshots/reading-output.png) | Compared Psalm 23 and John 3:16 in the owner page, anonymous share, PDF and Word. Tested partial passages, Roman numeral book names and customized text. |
| [Occasional Prayers](screenshots/occasional-prayers.png) | Checked import, search, attribution, preview, substitution, cancel, retry and insertion. [Catalog scope](occasional-prayers.md) covers all 2,992 entries in 19 collections. Verified every source link against a fresh companion build and tested insertion from ACNA 2019, David Taylor and Other prayers. |
| [Edit liturgy](screenshots/edit-liturgy.png) | Checked owner access, repeated headings, failed saves, conflicts, undo, focus after omission and stable prefaces. |
| [Guidance](screenshots/rubric-guide.png) | Checked both rites and confirmed planner guidance stays out of worship outputs. |
| [Review service](screenshots/review-service.png) | Checked direct downloads, live link corrections, queued creation, stale confirmations and one-download reference fallback. |
| [Local practice](screenshots/review-local-practice.png) | Compared appointments and outgoing Planning Center item order and hashes. Verified intentional choices, date retention and invalidation. The retained-date check can trace the 50 undo entries kept by the service. |

Independent engineering and usability reviews accompanied the changes. Browser checks cover 1280, 768, 390 and 320 pixels. Planning Center writes use test doubles. No production credentials, licensing approvals or remote publication are required for these checks. Full Holy Week rite design remains separate from the additional reading controls.
