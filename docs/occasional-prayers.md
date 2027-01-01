# Occasional Prayers

In Plan, add a custom element where the prayer should appear. Open **Find a prayer from Occasional Prayers**. Choose a collection or search across all 2,992 entries by title, author, topic or wording. Search runs locally. The catalog loads only when you open the picker. Following a source link opens the companion site in a new tab.

Choose a result to check the full text, edition and credit. **Use this prayer** puts a copy with its source link in the editor. Save a new element when you are ready. Changes to an existing element save automatically. Replacing a draft requires confirmation. Later changes to the catalog leave saved services unchanged.

## Catalog coverage

The catalog uses the Markdown at [Occasional Prayers revision e5879685](https://github.com/rwillers/occasional_prayers/tree/e5879685d92c2c1515f5e8fcc7a9d8e899622d87). The project owner authorized exposing the full companion collection in this integration. Keep the original wording and attribution. Check any separate permission needed for adaptations or redistribution, particularly for modern texts. The companion site notes permission for the David Taylor collection. This integration makes no additional licensing claim.

| Collection | Entries |
| --- | ---: |
| ACNA 2019 prayers and collects | 167 + 132 |
| Church of England 1559 and 1662 | 28 + 19 |
| Church of Ireland 2004 | 39 |
| W. David O. Taylor | 10 |
| Other prayers | 12 |
| Parish Prayers, parts I through VI | 641 + 265 + 122 + 423 + 248 + 99 |
| Prayers of the Early Church | 148 |
| US 1928 prayers and collects | 53 + 107 |
| US 1979 prayers and contemporary and traditional collects | 163 + 158 + 158 |
| **Total across 19 collections** | **2,992** |

The picker preserves each entry’s title, body, author or attribution where supplied, collection and source link. Credits for *Parish Prayers* expand the source’s trailing asterisk to “adapted or abbreviated”. The picker offers substitutions only for marked names and pronouns. It keeps repeated names together in the Vigil, permits separate names for two people, and does not add an Amen. Source line breaks become Markdown hard breaks.

## Refreshing the catalog

With the companion checkout beside Ordinarium, verify the pinned catalog from this repository.

```sh
python scripts/import_prayers.py ../occasional_prayers --check
```

For a new edition review the source changes, permissions, collection inventory, credits and personalization markers. Update the revision, collection counts and labels in `scripts/import_prayers.py`. Run the command without `--check` to regenerate the catalog from the committed tree. Inspect the diff and run `tests/test_prayers.py` and the opt-in Chromium test `tests/browser_prayers.py`. Verify the links against a fresh Pelican build of the pinned revision.
