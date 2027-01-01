# Scripture permissions and provenance

A reference link is always the fallback. Select World English Bible explicitly for the full-text pilot. There is no automatic translation substitution. A service stores the citation and choices. It does not copy the passage into revisions, history, personal favorites or Planning Center.

| Source | Retrieval and cache | Owner and preview | Live share | Print, PDF and Word | Offline | History, search, Planning Center |
| --- | --- | --- | --- | --- | --- | --- |
| World English Bible, classic USFX | Local, public domain | Text | Text | Text | Permitted | References |
| ESV, NRSV and NIV | Disabled | Reference | Reference | Reference | Reference | Reference |
| 2019 New Coverdale Psalter | No verified corpus or license | Reference | Reference | Reference | Reference | Reference |

The World English Bible [source mirror](https://github.com/seven1m/open-bibles) lists eng-web.usfx.xml as public domain. Its embedded preface confirms this. Preserve the edition name with each passage. Rebuild from the pinned source with

```sh
gh api repos/seven1m/open-bibles/git/blobs/c898213b278127896f583501b29ae09b89f3d009 --jq .content | base64 -d > /tmp/web.xml
python scripts/import_web.py /tmp/web.xml
```

The importer verifies SHA-256 and indexes verse text without notes, headings or cross references. The reader supports numbered verse ranges across chapters, comma-separated whole verses, and individual chapters up to 200 verses. Verse fragments, ambiguous references and missing verses fall back as a whole. No scraping or remote requests are required for this edition.

## Crossway

Received & Given registers its own domain and uses a protected, allowlisted preview. That does not establish eligibility for Ordinarium. The server-side adapter is disconnected from routes and credentials. Do not copy the other site's token. Before activation verify [Crossway conditions](https://api.esv.org/), register Ordinarium, document permission for each destination, confirm limits and exact attribution, configure an independent secret, add rate limits and no-store responses, and verify canonical references and complete verse coverage against an approved manifest. Recheck terms when the audience or distribution changes. No permission should be inferred from a successful API call.
