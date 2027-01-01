# Planning several weeks of worship

The six changes build on each other in order. Merge the stack from the bottom up. Apply SQLite migration 048 or D1 migration 0011 before running the updated application on an existing database. Do not run init-db on existing data.

| Change | Try it | Automated coverage |
| --- | --- | --- |
| [Defaults](screenshots/planning-defaults.png) | Invite a member in Settings, publish a reviewed snapshot, then adjust one service’s time. | test_planning_defaults.py, test_planning_time.py, browser_planning_defaults.py |
| [Date review](screenshots/planning-date-review.png) | Enter one Sunday or several dates. Inspect readings and overrides. Change one exception before confirming. | test_date_review.py, browser_date_review.py |
| [Seasonal presets](screenshots/planning-presets.png) | Save selected fields from a template. Try two Lent rules, choose one and compare with the base. | test_seasonal.py, test_planning_defaults.py |
| [Calendar](screenshots/planning-calendar.png) and [schedules](screenshots/planning-schedule-mobile.png) | Use Services → Plan a schedule. Save weekly reminders separately from creating the dates. | test_planning_calendar.py, test_recurrence.py, test_pco_batch_sync.py, browser_pco_schedule.py |
| [Search and reuse](screenshots/planning-search.png) | Find a reference in Past services. Preview the selection in the editor, insert it and undo. | test_text_library.py, browser_text_library.py |
| [Comparison](screenshots/planning-compare.png) | Compare a service with its original template, a current version or another service. | test_service_comparison.py, test_planning_time.py, browser_text_library.py |

The calendar shows only the current planner’s services. A saved schedule creates no records until confirmation. Seasonal snapshots derived from a parish template require active membership. Existing services keep their own copy. The date review follows the observances supplied by Ordinarium’s calendar. The transfer test uses a simulated calendar change.

## March rehearsal

Use March 7 and 14, 2027 with 08:00 and 10:00 services in America/New_York. Assign a different template to each time. The appointed Sundays are Lent IV and Lent V. With the first service already present, review should skip it and propose three additions. Simulate a failure after creating one service, retry, and confirm four total. Repeating the confirmation must leave the total unchanged.

Creation and publication are separate. The date-specific Planning Center calculation gives 13:00 and 15:00 UTC on March 7, then 12:00 and 14:00 UTC on March 14. Queued publication tests use simulated remote writes and future dates. They also check a changed revision, a repeated time in autumn and a nonexistent spring time.

Run the normal pytest suite and the opt-in Chromium suite from the repository root. For Chromium, install Playwright and its browser or set CHROMIUM_PATH to an installed executable.

```sh
python -m pytest -q
python -m pytest -q tests/browser_*.py
cd cloudflare
npm test
npm run typecheck
```
