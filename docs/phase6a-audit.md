# Phase 6A · Source and architecture audit

Reviewed [main at b98bc64](https://github.com/rwillers/ordinarium/tree/b98bc644874fb5094a0862b24b80553b32cc3ccd). Initial audit and implementation record. The seven Phase 6 directions stand with one amendment. In 6E, compare ProPresenter approaches before choosing one.

## Source status

The project owner supplied the 2019 ACNA Book of Common Prayer as BCP-2019-MASTER-5th-PRINTING-05022022-3.pdf (814 PDF pages, SHA-256 b304782a708be12220aab4cfc406a777ccf5eaf55fd02e39798c53701ebf4538). The source file stays outside the repository. The following references use printed pages followed by PDF pages in parentheses.

- Additional Directions pp. 142–143 (152–153) agree with all 20 entries in the [tracker](../TODO.md#eucharistic-ordering-from-additional-directions). This is a rearrangement of the Anglican Standard Text, not a separate historic edition.
- Page 116 (126) uses two distinct marks. The dagger comments on a paragraph absent from the historical book. Retain that paragraph. The double dagger after the cup words marks distribution. The Lord’s Prayer follows distribution. The remaining consecration text is an alternative post-Communion prayer. Offer one ending at a time.
- Pages 118–120 (128–130) distinguish the ordinary introduction, optional invitation, distribution and thanksgiving. Additional Directions do not specify a separate opening introduction. Confirm the editorial treatment of the lead-in before enabling the preset.
- Page 112 (122) makes the Exhortation optional. Page 140 (150) identifies Advent I, Lent I and Trinity Sunday as traditional occasions. The 1662 list includes the Exhortation without brackets. Recommend including it in the preset with an explicit omission option, without imposing a new rule on the other orders. The full text is on pp. 147–148 (157–158).

The copyright notice (PDF p. 4) credits ACNA for both the book and the New Coverdale Psalter. It encourages churches to incorporate selections in worship materials. It directs other permission requests to Anglican House Publishers, Rights and Permissions, at info@anglicanhousepublishers.org. The project owner confirmed approval for noncommercial church liturgy planning. The source PDF stays outside the repository. Check any separate Psalter and third-party conditions before expanding the corpus. No blanket app license is inferred from noncommercial status. Keep the independent Scripture API restrictions in force. The liturgical checks below refer to the supplied fifth printing.

## AST mapping

Fresh SQLite schema contains 29 stock rows each for AST and Renewed Ancient Text. IDs below document the current catalog. Future logic should use named roles in a versioned rite definition. The mapping is source-checked. Review the resulting service against the book before release.

| Order | Element | Current source and treatment |
| --- | --- | --- |
| 1 | Lord’s Prayer | 1283, new opening placement. Check lead-in and form separately. |
| 2 | Collect for Purity | 1263 |
| 3 | Decalogue | 1264 with law.form set to decalogue, supported by 1292. Show any changed selection. |
| 4 | Collect of the Day | 1268, keep date resolution |
| 5 | Lessons | 1269–1272, retain appointed, extra and overridden readings |
| 6 | Nicene Creed | 1274, before sermon |
| 7 | Sermon | 1273 |
| 8 | Offertory | 1279, keep sentence and music |
| 9 | Prayers of the People | 1275, check trailing Exhortation rubric |
| 10 | Exhortation | Rubric only in 1275. See pp. 147–148 and frequency directions above. Avoid a duplicate rubric. |
| 11 | Confession and Absolution | 1276 |
| 12 | Comfortable Words | 1277 |
| 13 | Sursum Corda | 1280, retain preface |
| 14 | Sanctus | 1281 |
| 15 | Prayer of Humble Access | 1285, moves before consecration |
| 16 | Consecration and administration | 1282 through the double dagger after the cup words, then distribution in 1287. Distinguish invitations from distribution. |
| 17 | Lord’s Prayer | Preserve the existing 1283 identity here. |
| 18 | Post Communion Prayer | 1288 or the remainder of 1282, as directed on p. 116. Apply memorial wording options to the correct segment. |
| 19 | Gloria | 1267, retain seasonal review |
| 20 | Blessing | 1289 |

Preview the seven stock rows outside the list individually. These are Acclamation (1262), Kyrie (1265), Trisagion (1266), Peace (1278), Fraction (1284), Agnus Dei (1286) and Dismissal (1290). Propose leaving them out of this order while preserving their settings for restoration. Flag attached notes, music and parish wording. Never silently split a parish replacement or move a private instruction to a different passage.

## Findings and proposed sequence

1. **Placement identity and recovery.** In ordinarium/plan_items.py lines 53–116 a source token can be used once. In an isolated three-row probe requesting 1, 2, 1 yielded 1, 2, 3. An invented suffix was ignored and the unused row appended. Store placements separately from the stock catalog. Give each a stable ID, source, segment, role and optional form override. Keep legacy tokens on existing placements. Use a shared prayer form by default. Reject missing references on save. Avoid adding fragments as auto-included stock rows. Read old snapshots without rewriting them. Test additive SQLite and D1 migrations and rollback before enabling new writes.
2. **Rite definitions and downstream behavior.** Centralize role, audience, order, rubric and option rules. The renderer currently dispatches by title (service_option_rendering.py lines 37–50, 125–126) and text_rendering.py assumes Eucharistic headings. service_comparison.py lines 98–118 overwrites equal titles. Compare each semantic placement separately. planning_defaults.py lines 227–232 strips unfamiliar tokens from parish templates. Remap copied placements and dependencies together in service_copy.py and record them in service_history.py. Preserve discussion, music and private instruction anchors in team_services.py. Never copy private data to an unrelated plan. Select by placement and classify by source in document_editions.py. Keep format 1 frozen editions readable. pco_sync.py lines 541–568 rejects duplicate identifiers. Preserve remote links for existing rows and verify retry, removal preview and independently added items.
3. **AST preset and sign-off.** In Plan → Reorder, show 1662 Order only for AST. Preview moved, added, omitted and split elements with a choice for any unresolved local wording. Label opening and post-Communion placements in planning and navigation without changing spoken text. Apply in one revision after pending saves. Reapplying must be idempotent. Cancel, stale preview and failed save must leave the current plan intact. Undo must restore the exact prior order, preferences and attachments. Keep Default and Penitential behavior covered for both existing rites.

## Verification and later sources

35 existing tests passed across service comparison, Planning Center sync, document editions, planning defaults and text override rendering. Isolated probes exposed repeated-row loss, same-title comparison loss and the duplicate publication guard. These observations describe the starting point. The implementation checks below are separate from this baseline.

For each PR, require independent code and usability review, keyboard and responsive checks at 320, 390, 768 and 1280 pixels, local SQLite and gateway tests. Include personal and parish templates, named versions, change of order during review, exports, role-specific copies, links, offline navigation, approval after editing and simulated Planning Center retries. Use synthetic Scripture only. Require a separate liturgical comparison for the preset.

For 6B, verify Office texts, canticles, calendar exceptions, lectionary tables and cycle rules, and New Coverdale Psalter rights independently. Keep references where rights are unresolved. For 6C and 6D, source the proper rites with their directions, including combined baptism and confirmation, before defining composition rules. For 6E compare text import, native document support, presentation interchange and live control on real operator workflows, platform/version support, formatting, offline reliability, privacy and maintenance. Do not select an approach until that evaluation.

## 6A.1 verification

Use a synthetic AST plan containing both prayer placements. No public preset is enabled. [Plan on a phone](screenshots/ord6-placements.png) shows the two independently selectable rows. Check that disabling the opening survives a reload, copying to a parish, undo and redo without moving music or private data. Existing numeric IDs remain readable. The existing order, disabled and snapshot JSON fields hold explicit placement keys, so no new schema or database reset is required. Older application versions ignore new keys. Keep the preset unavailable until all readers and writers support them.

## 6A.2 verification

In a synthetic plan, use the keyboard to open the earlier prayer’s options. By default it follows the later form. Set a different form, reload and check that the later prayer is unchanged. Test separate mobile choices, [Celebrate navigation](screenshots/ord6-navigation.png), [bulletin sections](screenshots/ord6-bulletin.png), private discussions and Planning Center previews. Compare against a single-prayer plan. Both worship headings remain canonical while navigation identifies the opening occurrence. A parish wording replacement must remain private by default.

These are placement tests using existing catalog material. The synthetic order is not the 1662 liturgy. The complete preset follows in 6A.3.

## 1662 Order verification

In a dated Anglican Standard Text service, choose **Plan → Reorder → 1662 Order**. Review the [desktop](screenshots/1662-desktop.png) or [phone](screenshots/1662-phone.png) layout. Cancel leaves the plan unchanged. Apply saves a single revision. Undo restores the full previous plan. Switching to Default or Penitential manually restores the previous Law, Creed and omission settings for that plan where available.

The 2019 BCP directions determine the order. This is a rearrangement of the current text. The opening prayer begins with the shared prayer rubric and omits the transitional introduction. The later prayer retains its introduction. The Exhortation starts included and may be unchecked. The Gloria starts omitted during Advent, Lent and Holy Week or if already omitted. Check fast days and local decisions in Plan. Reorder lets the planner choose the usual Post Communion Prayer or the remainder of the Prayer of Consecration. The memorial acclamation setting accompanies the remainder.

An independent reviewer checked the 20 entries against printed pp. 142–143 and both endings against p. 116. The Exhortation matched pp. 147–148 after whitespace and formatting normalization. The four lesson rows and two Communion sections account for the difference between the 20 entries and 24 included rows in a full plan.

For combined acceptance, verify both endings with a standard and an alternate prayer form. Check the handling of a local wording conflict. Try a custom section after the Peace, an omitted Exhortation and music on a section left out of the order. Verify named versions, a frozen approved copy, a bulletin and a Planning Center preview. Reopen an existing service in a second tab and save a change before applying the first tab’s preview. The stale preview must require a reload.

Run the focused tests with pytest on tests/test_order_1662.py, tests/test_1662_text.py and tests/browser_1662.py. Repeat with ORDINARIUM_TEST_GATEWAY_BACKEND=gateway. The implementation uses existing JSON order, option and planning metadata fields. No migrations or database reset are required. Before rolling back to code without this preset, restore affected drafts to a supported order. Older readers cannot interpret the new placement.
