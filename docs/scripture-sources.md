# Scripture permissions and provenance

A reference link is always the fallback. The first verified ESV preview retires World English Bible for new selections when the retirement flag is enabled. Existing WEB selections remain readable. There is no automatic translation substitution. A service stores the citation and choices. It does not copy the passage into revisions, history, personal favorites or Planning Center.

| Source | Retrieval and cache | Owner and preview | Live share | Print, PDF and Word | Offline | History, search, Planning Center |
| --- | --- | --- | --- | --- | --- | --- |
| World English Bible, classic USFX | Local, public domain | Text | Text | Text | Permitted | References |
| ESV | Worker only, no cache | On-demand preview | Reference | Reference | Reference | Reference |
| NRSV and NIV | Disabled | Reference | Reference | Reference | Reference | Reference |
| 2019 New Coverdale Psalter | BCP fifth printing, pp. 270–467, approved noncommercial church planning | Text | Text | Text | Permitted | References |

The World English Bible [source mirror](https://github.com/seven1m/open-bibles) lists eng-web.usfx.xml as public domain. Its embedded preface confirms this. Preserve the edition name with each passage. Rebuild from the pinned source with

```sh
gh api repos/seven1m/open-bibles/git/blobs/c898213b278127896f583501b29ae09b89f3d009 --jq .content | base64 -d > /tmp/web.xml
python scripts/import_web.py /tmp/web.xml
```

The importer verifies SHA-256 and indexes verse text without notes, headings or cross references. The reader supports numbered verse ranges across chapters, comma-separated whole verses, and individual chapters up to 200 verses. Verse fragments, ambiguous references and missing verses fall back as a whole. No scraping or remote requests are required for this edition.

## Crossway

The site owner confirmed strictly noncommercial use and supplied the [API v3 conditions](https://api.esv.org/) and [copyright notice](https://api.esv.org/#copyright). Recheck eligibility before changing funding, access or distribution. Keep the new application separate from Received & Given.

- The service owner explicitly requests one appointment and portion in Plan or Edit liturgy. The server resolves it against that service’s date and observance. Only single-chapter contiguous ranges and complete Psalms with verifiable verse numbers qualify. Other selections retain a reference.
- The gateway meters all requests against a single rolling log of timestamps with ceilings of 60 per minute, 1,000 per hour and 5,000 per day. Passage selection is capped below half a book and at most 500 verses. The reader clears the previous passage when the choice changes or the dialog closes. The reference and original ESV marker stay visible with a source link. The footer links to /copyright.
- No API passage is written to storage, logs, history, search, preview screenshots, print, offline content, public sharing, exports or Planning Center. All those service outputs use the reference. Any future redistribution must satisfy the 500-verse cap, less than half of each book, and less than half of the total work, with the specified notices. Do not allow API passages into AI tools, monitoring replay or automated captures.
- Apply migration 049 to an existing SQLite database or 0012 on D1. The only activation record is the source code and first successful validation time. Reverting the feature flags leaves that row and all service choices intact.
- The staging web Worker requires its own encrypted ESV_API_TOKEN. The gateway injects it only into the fixed Crossway request. Flask receives a placeholder. Without the secret the preview is disabled. ESV_PREVIEWS_ENABLED permits previews. WEB_DISABLED retires WEB for new choices only after one complete, validated response. Production generation explicitly disables both flags pending separate rollout.
- For staging validation a human owner can open a dated service, choose an appointed reading and press Preview ESV. Check the reference, verse coverage, marker and copyright link privately. Report only success or failure. Use synthetic fixtures in all automated tests and agent reviews.
