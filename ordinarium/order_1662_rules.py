"""Rite-specific order and settings shared by previews and selective copies."""

from .placements import EXHORTATION, OPENING, RITES

AST = "Anglican Standard Text"
DEFAULT = tuple(RITES[AST].roles)
ORDER = (
    OPENING,
    1263,
    1264,
    1268,
    1269,
    1270,
    1271,
    1272,
    1274,
    1273,
    1279,
    1275,
    EXHORTATION,
    1276,
    1277,
    1280,
    1281,
    1285,
    1282,
    1287,
    1283,
    1288,
    1267,
    1289,
)
HISTORIC = tuple(f"text:{v}" if isinstance(v, int) else v for v in ORDER)
EXCLUDED = tuple(t for t in DEFAULT if t not in HISTORIC)
PENITENTIAL = tuple(
    f"text:{i}" for i in (1262, 1263, 1264, 1276, 1277, 1265, 1266, 1268)
)
FORMS = {"law.form": "decalogue", "creed.form": "nicene"}


def remember(hidden, options):
    return {
        "hidden": sorted(set(hidden).intersection(DEFAULT)),
        "forms": {k: options[k] for k in FORMS if k in options},
    }


def recover(hidden, options, restore):
    hidden.difference_update((*EXCLUDED, OPENING, EXHORTATION))
    if restore:
        if restore.get("seasonal_gloria"):
            hidden.discard("text:1267")
        hidden.update(restore["hidden"])
    for key, value in FORMS.items():
        if options.get(key) == value:
            options.pop(key, None)
            if restore and key in restore["forms"]:
                options[key] = restore["forms"][key]


def align_copy(before, after, disabled, options, fields, restore=None):
    """Keep a change of order coherent without importing unrelated preferences."""
    entering = EXHORTATION in after
    if entering == (EXHORTATION in before):
        return disabled, options
    hidden = set(disabled)
    forms = dict(options)
    if entering:
        hidden.update(EXCLUDED)
        forms.update(FORMS)
    else:
        recover(hidden, forms, restore)
    if "enabled" not in fields:
        disabled = [token for token in disabled if token in hidden]
        disabled.extend(sorted(hidden.difference(disabled)))
    if "service_option_values" not in fields:
        options = forms
    return disabled, options
