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
