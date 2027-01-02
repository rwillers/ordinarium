# Daily Office verification

## 6B.1 · Appointments and scheduling

Source is the supplied 2019 BCP fifth printing recorded in [the audit](phase6a-audit.md). See pp. 734–737 for the rules and pp. 738–763 for the tables. The data contain references only. Check all 366 dates in each Office and seven movable days in each Office. The two-year arrangement selects the morning column in odd civil years and evening column in even years. Division between Offices is optional. First lesson in the morning and second in the evening is an editorial default. Psalm appointments remain independent.

For the monthly cycle, the 31st starts with Psalms 121 and 134 respectively, both within the permitted Songs of Ascents. Use monthly appointments by default and offer the festal alternatives. For principal Sunday Morning Prayer choose the appointed Sunday psalm and two Sunday lessons. Other Holy Day substitutions are optional if those readings will not be used at the Eucharist.

Office creation stays disabled until the corresponding rite is ready. Existing weekly schedules retain their weekdays. Longer ranges are reviewed in groups of at most 100 services, keeping each date together. Each group needs explicit confirmation. A saved pattern does not create services automatically.

- Run `pytest tests/test_office*.py tests/test_date_review.py tests/test_recurrence.py tests/test_planning_calendar.py`.
- Run `pytest tests/browser_date_review.py` with Playwright and Chromium. Compare the [desktop](screenshots/schedule-days.png) and [mobile](screenshots/schedule-days-mobile.png) schedule layouts. Check the proposed dates, refresh after editing and retry a partial confirmation.

## 6B.2 · New Coverdale Psalter

The supplied fifth printing, printed pp. 270–467, provides 150 psalms and 2,512 numbered verses. The left column of p. 295 is New Coverdale. The parallel King James version is excluded. Run `python scripts/import_coverdale.py PATH_TO_PDF --check` with PyMuPDF. Independent comparison with Poppler matched the full sequence, punctuation and half-verse marks after whitespace normalization.

Use Psalm 119:1–8 in the existing psalm picker, choose New Coverdale and Full text, change translations and return, save and reload. Compare the [desktop](screenshots/coverdale-desktop.png) and [mobile](screenshots/coverdale-mobile.png) previews. Use semicolons between a verse selection and a new whole psalm, as in Psalms 31:1–6; 91. Out-of-range verses are rejected. In particular, some existing Eucharistic references use different numbering for Psalms 33 and 71.

Run `pytest tests/test_psalter.py tests/test_coverdale_corpus.py tests/test_scripture.py tests/test_reading_choices.py tests/browser_reading_choices.py` with Chromium. Service history and Planning Center retain references. The choice of Gloria Patri after each or at the end belongs to the Office settings in 6B.3.

## 6B.3 · Morning and Evening Prayer

The Office catalogue uses stable placements beginning at 710000 and 720000. These are virtual stock rows, with the same ordering and custom insertion paths as the existing rites. No migration is required. Templates keep liturgical preferences but exclude one-off Scripture and psalm substitutions and the choice to use other Holy Day readings. An Office leader is a liturgical choice independent of editing rights.

The 2019 BCP, fifth printing, pp. 11–31, 41–56 and 79–88 supplies the rites and supplemental canticles. Scripture sentences are identified by reference. Only eligible appointed references use the existing on-demand ESV preview. No expanded allowlist or text persistence. Easter VI, Year B uses the New Coverdale short selection on p. 724. The most recent Sunday or Principal Feast supplies a weekday collect when one is not appointed.

- Run `pytest tests/test_office*.py tests/test_placements.py tests/test_review_exceptions.py tests/test_recurrence.py` and `pytest tests/browser_offices.py` with Chromium. Review [desktop planning](screenshots/office-plan.png) and [mobile settings](screenshots/office-settings-mobile.png).
- Verify same-day Offices, two-year split and restored positions, lay and ordained leadership, sermon positions, Easter week invitatory, Lent, source references, audience permissions, date changes, undo, publication and offline editions. Keep live Scripture previews out of automation.

## 6B.4 · Compline and combined verification

Compline uses the short readings and psalms of pp. 57–65. The default is Psalms 4, 31:1–6, 91 and 134 with Jeremiah 14:9. Choose Other to specify a different reference. Selecting an appointed reading again removes the custom replacement. The Gloria Patri follows the psalms. Blank collect selections follow the Saturday rotation. A bishop or priest may pronounce absolution as directed on p. 65. No additional formula has been supplied.

- Run `pytest tests/test_compline_text.py tests/test_daily_office_outputs.py tests/test_office*.py`. Check print and document output, service review, offline editions, references in search and Planning Center payloads and frozen service isolation.
- Run `pytest tests/browser_compline.py tests/browser_offices.py tests/browser_date_review.py` with Playwright and Chromium. Verify grouped creation, settings, custom ranges, switching back to an appointed reading, multiple collects, save and reload, and Celebrate navigation. Compare [desktop](screenshots/compline-desktop.png) and [mobile](screenshots/compline-mobile.png).
- Test the three Offices alongside both Eucharistic rites. No live ESV text or external Planning Center calls are needed. The Daily Office lectionary includes whole chapters and open-ended citations outside the existing conservative ESV preview rules. Those always remain references.
