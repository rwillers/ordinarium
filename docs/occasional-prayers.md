# Occasional Prayers

In Plan, choose where to add a custom element, then open **Find a prayer from Occasional Prayers**. Search by title, topic or author. The search also checks the words of editable prayers. Read the edition label before choosing. **Use this prayer** puts a copy and its source in the editor. You can edit it before saving a new element. Changes to an existing element save automatically. Replacing an existing draft requires confirmation. A later catalog update leaves saved services unchanged.

## Edition and reuse audit

The catalog comes from [Occasional Prayers](https://github.com/rwillers/occasional_prayers/tree/e5879685d92c2c1515f5e8fcc7a9d8e899622d87) at commit `e5879685d92c2c1515f5e8fcc7a9d8e899622d87`. The companion site’s Markdown is the transcription source. No names or searches go to that site. Opening a source link visits the site in a new tab.

| Collection | Included | Reuse basis |
| --- | --- | --- |
| The Episcopal Church, US Book of Common Prayer, 1928 | 10 editable prayers, listed below | Historical US publication. The maximum 95-year US copyright term has elapsed for the 1928 text. See [US Copyright Office Circular 15A](https://www.copyright.gov/circs/circ15a.pdf). This assessment covers the original wording, not modern commentary or adaptations. |
| Anglican Church in North America, Book of Common Prayer, 2019 | 167 titles and source links | No separate grant for editable copies and redistribution was verified. No prayer body is included. |
| W. David O. Taylor | 10 titles and source links | The companion site notes permission for its collection. No permission to reproduce it in Ordinarium was verified. |

The selected [1928 entries](https://occasionalprayers.com/tec1928/index.html) cover the Church (6), rain (15), schools (23), children (25), Christian service (27), social justice (28), a sick person (32), a sick child (33), a person under affliction (34), and thanksgiving for the harvest (44). These historical texts permit local storage, search, adaptation, sharing, printing, export and offline copies in the US. The source credit remains part of the editable text. The picker expands the optional name in 32 and changes only the marked personal pronouns in 32–34. It preserves the emphasized Amen. Other editions are never substituted automatically.

## Refreshing the catalog

Run the following from the Ordinarium repository with a checkout of the companion site beside it.

```sh
python scripts/import_prayers.py ../occasional_prayers --check
```

To refresh, review the upstream changes and update the pinned revision in `scripts/import_prayers.py`. The script reads the committed files at that revision. A changed editable file stops the import. Recheck each source, publication date, permission for all uses, wording, author and personalization markers before changing its SHA-256 entry in `APPROVED`. Keep other prayers as links. Run the command without `--check` to regenerate the static catalog. Inspect the diff and run `tests/test_prayers.py` and the opt-in Playwright test `tests/browser_prayers.py`.
