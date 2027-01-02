# Special liturgies of Lent and Holy Week

The 2019 BCP fifth printing supplied for church planning is the source. See the source register in the Phase 6A audit. An explicit choice stores the rite within existing service options. Reused Eucharistic rows retain their Anglican Standard Text identities. Required sections follow the appointed sequence. Local additions stay with the preceding retained section. Existing plans retain their own order. No schema change or database reset is needed.

Run `pytest tests/test_special*.py` and `CHROMIUM_PATH=/usr/bin/chromium pytest tests/browser_special*.py`. Browser checks use local services, with external requests blocked. Review the template and parish paths, shared, reader, musician and celebrant editions, Planning Center preparation, Word and PDF.

## 6C.1 · Ash Wednesday

Check February 10, 2027. See pp. 543–552. Move the Invitation with its silence, omit ashes, change the Officiant and check the prayer for pardon replaces absolution. With Communion, resume at the Offertory with the Lenten preface. Otherwise follow the Peace with the Lord’s Prayer. Verify the [desktop](screenshots/ash-settings.png) and [mobile](screenshots/ash-settings-mobile.png) settings.

## 6C.2 · Palm Sunday

BCP pp. 554–558. Choose March 21, 2027 and verify the entry Gospel is Mark 11:1–11a and the shorter Passion is Mark 15:1–39. Compare [reader assignments](screenshots/palm-readers.png) with the [mobile plan](screenshots/palm-plan-mobile.png). Reader names appear in the service, including shared and printed copies. Check the parts and the standing and kneeling cues in the reader edition. Saved templates omit names. Repeat in Years A and C with the longer Passion and check the procession appears once. Run the special tests above and `pytest tests/test_passion_outputs.py`.

## 6C.3 · The Triduum

BCP pp. 559–580 and 689. Choose March 25–27, 2027. Verify the fixed propers on Maundy Thursday. The calendar offers the displaced Annunciation on Monday after the octave as a planning convention and preserves previously selected observances. Evening scheduling uses 4 p.m. local time as an editorial lower bound. The optional Canadian opening sentences are referenced by page, and the foot-washing anthems by citation.

Use [Link this service](screenshots/triduum-linked.png) in two plans. Verify the link disappears on undo, stays within the workspace and year, and never appears on shared copies. Check [Friday settings](screenshots/friday-settings-mobile.png), the Solemn Collects, reserved Communion only, one Lord’s Prayer and the silent departure. Verify both Saturday collects, psalms and prayers. Run `pytest tests/test_triduum.py tests/test_special*.py tests/browser_special.py` with Chromium.

## 6C.4 · The Great Vigil of Easter

See BCP pp. 581–595, with initiation from pp. 162–172 and 183–196. Test Saturday, March 27, 2027 after sunset and Sunday, March 28, 2027 before sunrise. Both retain the scheduled civil date and use Easter propers. Local scheduling guardrails reject a Saturday time before 4 p.m. and a Sunday time at or after 9 a.m. These are editorial checks. The planner must confirm actual local sunset and sunrise.

Use the [lesson selector](screenshots/vigil-lessons.png) to change the default Creation, Red Sea and dry bones readings. This initial selection is editorial. Move Exodus to another position, select a different response and verify the three-lesson minimum. Check that the response, silence and collect follow the lesson in reader and celebrant copies. The alternate collect for Zephaniah applies when the Solemn Collects were omitted on Friday.

Check [initiation](screenshots/vigil-initiation-mobile.png) after the lessons and after the sermon. Test a bishop, priest, authorized deacon, deacon and lay reader. Confirm the lay dismissal and Prayers of the People even when using the alternate text. Use `pytest tests/test_vigil*.py tests/test_special*.py tests/test_triduum.py tests/test_passion_outputs.py` and both special browser files.

Special templates are date-specific. To protect personal and parish Eucharist defaults they are available for reuse on their appointed dates and cannot replace an all-year default. Triduum links are planning aids. A link does not change another service’s Communion choices.
