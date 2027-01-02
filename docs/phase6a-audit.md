# Phase 6A · Source and architecture audit

Reviewed [main at b98bc64](https://github.com/rwillers/ordinarium/tree/b98bc644874fb5094a0862b24b80553b32cc3ccd). Planning only. The seven Phase 6 directions stand with one amendment. In 6E, compare ProPresenter approaches before choosing one.

## Source status

The controlling source is the ACNA 2019 Book of Common Prayer, Anglican Standard Text (AST) and Additional Directions. The 1662 Order is a rearrangement of this rite. Importing a historical English prayer book would change the text and the scope. The [tracker](../TODO.md#eucharistic-ordering-from-additional-directions) agrees with all 20 entries in this [secondary transcription of Additional Directions](https://github.com/frpaulas/pb2019/blob/45fb92de3960e64801aee19f2befd6cf33ab58b7/src/lib/data/services/139-144_additional_directions_eucharist.json#L242-L353). The [transcribed AST footnote](https://github.com/frpaulas/pb2019/blob/45fb92de3960e64801aee19f2befd6cf33ab58b7/src/lib/data/services/105-122_anglican_standard.json#L1030) locates distribution immediately after the cup words. The second Lord’s Prayer follows distribution. The remaining consecration text is an alternative post-Communion prayer. Present one choice there. Do not automatically say both endings.

The [official site](https://bcp2019.anglicanchurch.net/) was inaccessible from the audit environment (403). No authoritative full source or redistribution terms were located in the checkout or targeted Drive search. The secondary witness identifies passages to verify. It does not establish permission to reuse material. Before shipping the preset, record the official edition, page, URL or file digest, errata, proofreader and permitted uses. Check the footnote and its adjacent note separately, the opening prayer lead-in and ending, Communion invitations, Exhortation and post-Communion alternatives. Confirm permission and attribution for web, modifications, print, Word, offline and presentation separately. No conclusion that permission is denied.

## AST mapping

Fresh SQLite schema contains 29 stock rows each for AST and Renewed Ancient Text. IDs below document the current catalog. Future logic should use named roles in a versioned rite definition. Confirm all textual decisions against the official edition.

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
| 10 | Exhortation | Rubric only in 1275. Verify full source on pp. 147–148 and frequency directions. Avoid a duplicate rubric. |
| 11 | Confession and Absolution | 1276 |
| 12 | Comfortable Words | 1277 |
| 13 | Sursum Corda | 1280, retain preface |
| 14 | Sanctus | 1281 |
| 15 | Prayer of Humble Access | 1285, moves before consecration |
| 16 | Consecration and administration | 1282 through the double dagger after the cup words, then distribution in 1287. Distinguish invitations from distribution. |
| 17 | Lord’s Prayer | Preserve the existing 1283 identity here. |
| 18 | Post Communion Prayer | 1288 or the remainder of 1282, pending source confirmation. Apply memorial wording options to the correct segment. |
| 19 | Gloria | 1267, retain seasonal review |
| 20 | Blessing | 1289 |

Preview the seven stock rows outside the list individually. These are Acclamation (1262), Kyrie (1265), Trisagion (1266), Peace (1278), Fraction (1284), Agnus Dei (1286) and Dismissal (1290). Propose leaving them out of this order while preserving their settings for restoration. Flag attached notes, music and parish wording. Never silently split a parish replacement or move a private instruction to a different passage.

## Findings and proposed sequence

1. **Placement identity and recovery.** In ordinarium/plan_items.py lines 53–116 a source token can be used once. In an isolated three-row probe requesting 1, 2, 1 yielded 1, 2, 3. An invented suffix was ignored and the unused row appended. Store placements separately from the stock catalog. Give each a stable ID, source, segment, role and optional form override. Keep legacy tokens on existing placements. Use a shared prayer form by default. Reject missing references on save. Avoid adding fragments as auto-included stock rows. Read old snapshots without rewriting them. Test additive SQLite and D1 migrations and rollback before enabling new writes.
2. **Rite definitions and downstream behavior.** Centralize role, audience, order, rubric and option rules. The renderer currently dispatches by title (service_option_rendering.py lines 37–50, 125–126) and text_rendering.py assumes Eucharistic headings. service_comparison.py lines 98–118 overwrites equal titles. Compare each semantic placement separately. planning_defaults.py lines 227–232 strips unfamiliar tokens from parish templates. Remap copied placements and dependencies together in service_copy.py and record them in service_history.py. Preserve discussion, music and private instruction anchors in team_services.py. Never copy private data to an unrelated plan. Select by placement and classify by source in document_editions.py. Keep format 1 frozen editions readable. pco_sync.py lines 541–568 rejects duplicate identifiers. Preserve remote links for existing rows and verify retry, removal preview and independently added items.
3. **AST preset and sign-off.** In Plan → Reorder, show 1662 Order only for AST. Preview moved, added, omitted and split elements with a choice for any unresolved local wording. Label opening and post-Communion placements in planning and navigation without changing spoken text. Apply in one revision after pending saves. Reapplying must be idempotent. Cancel, stale preview and failed save must leave the current plan intact. Undo must restore the exact prior order, preferences and attachments. Keep Default and Penitential behavior covered for both existing rites.

## Verification and later sources

35 existing tests passed across service comparison, Planning Center sync, document editions, planning defaults and text override rendering. Isolated probes exposed repeated-row loss, same-title comparison loss and the duplicate publication guard. These observations describe the starting point. No new functionality was tested or deployed.

For each PR, require independent code and usability review, keyboard and responsive checks at 320, 390, 768 and 1280 pixels, local SQLite and gateway tests. Include personal and parish templates, named versions, change of order during review, exports, role-specific copies, links, offline navigation, approval after editing and simulated Planning Center retries. Use synthetic Scripture only. Require a separate liturgical comparison for the preset.

For 6B, verify Office texts, canticles, calendar exceptions, lectionary tables and cycle rules, and New Coverdale Psalter rights independently. Keep references where rights are unresolved. For 6C and 6D, source the proper rites with their directions, including combined baptism and confirmation, before defining composition rules. For 6E compare text import, native document support, presentation interchange and live control on real operator workflows, platform/version support, formatting, offline reliability, privacy and maintenance. Do not select an approach until that evaluation.
