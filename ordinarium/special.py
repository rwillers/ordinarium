"""BCP special liturgies. Only an explicit choice changes an existing AST plan."""

from datetime import date
from . import pastoral
from importlib import import_module
from .liturgical_dates import easter_date
from .placements import RITES

AST = "Anglican Standard Text"
TITLES = {
    **pastoral.TITLES,
    "ash": "Ash Wednesday",
    "palm": "Palm Sunday",
    "maundy": "Maundy Thursday",
    "friday": "Good Friday",
    "saturday": "Holy Saturday",
    "vigil": "The Great Vigil of Easter",
}
DATES = {
    -46: ("ash",),
    -7: ("palm",),
    -3: ("maundy",),
    -2: ("friday",),
    -1: ("saturday", "vigil"),
    0: ("vigil",),
}


def choices(day):
    if isinstance(day, str):
        try:
            day = date.fromisoformat(day)
        except ValueError:
            return {}
    if not day:
        return {}
    offset = (day - easter_date(day.year)).days
    return {slug: TITLES[slug] for slug in DATES.get(offset, ())}


def module(slug):
    if slug not in TITLES:
        raise ValueError("Choose an available liturgy.")
    return import_module(".special_" + slug, __package__)


def fields(options):
    slug = options.get("special.rite")
    from .triduum import LINK, RITES as triduum_rites

    options = module(slug).OPTIONS if slug else {}
    if slug in pastoral.TITLES:
        return {**options, **pastoral.fields(slug)}
    return {**options, "special.linked": LINK} if slug in triduum_rites else options


def validate(options):
    definitions = fields(options)
    for key, value in options.items():
        if key.startswith("special.") and key != "special.rite":
            if key not in definitions:
                raise ValueError("Choose settings for this liturgy.")
            allowed = definitions[key][1]
            if allowed is not None and value not in allowed:
                raise ValueError("Choose an available option.")
    if slug := options.get("special.rite"):
        if slug in pastoral.TITLES:
            pastoral.validate_names(options)
        module(slug).validate(options)


def compose(items, order, options):
    """Keep required rows in rubric order, anchoring parish additions by identity."""
    slug = options["special.rite"]
    stock = {RITES[AST].roles.get(i["token"]): i for i in items if i["type"] == "text"}
    rows = {}
    parts = module(slug).sequence(options)
    if slug in pastoral.TITLES:
        parts = pastoral.render(slug, options, parts)
    for part in parts:
        if isinstance(part, str):
            row = dict(stock[part], disabled=False)
            label = {
                "first_lesson": "First lesson",
                "second_lesson": "Second lesson",
                "psalm": "Psalm",
                "gospel": "Gospel",
            }.get(part)
            if label:
                row["placement_label"] = label
            if slug in ("burial", "marriage") and part == "gospel":
                row["text"] = row["text"].replace(
                    "Deacon or Priest", "Deacon or other Minister appointed"
                )
            if slug == "marriage":
                row["text"] = module(slug).adapt(part, row["text"], options)
            if slug == "vigil":
                row["text"] = module(slug).adapt(part, row["text"], options)
                if part == "second_lesson":
                    row["placement_label"] = "Epistle"
            if part == "collect" and not row.get("house_use_applied"):
                row["text"] = row["text"].replace("*Officiant*", "*Celebrant*")
            if (
                slug in ("baptism", "confirmation")
                and part in ("collect", "acclamation")
                and not row.get("house_use_applied")
            ):
                row["text"] = pastoral.speaker(row["text"], options)
            if part in ("first_lesson", "second_lesson"):
                row["text"] = row["text"].replace(
                    "One or more Lessons, as appointed, are read, the Reader first saying",
                    "The Reader says",
                )
            if part == "psalm" and not row.get("house_use_applied"):
                row["text"] = (
                    "*The Psalm may be said or sung.*\n\n**{{ psalm_reference }}**"
                )
            if slug == "ash" and part == "comfortable_words":
                row["text"] = row["text"].replace("Celebrant", "Officiant")
        else:
            key, title, text = part
            token = f"special:{slug}:{key}"
            row = dict(
                id=token,
                token=token,
                title=title,
                placement_label=title,
                detailed_title=title,
                type="text",
                canonical_type="ordinarium",
                text=text,
                disabled=False,
                default_order=len(rows),
            )
        if row["token"].startswith("special:vigil:lesson_"):
            from .vigil_lessons import DATA

            row["reference"] = DATA[int(key.split("_")[-1]) - 1][1]
        if row["token"].endswith(":passion"):
            from .passion import assignments

            row["assignments"] = assignments(options).replace("**", "")
        rows[row["token"]] = row
    custom = {i["token"]: i for i in items if i["type"] == "custom"}
    anchor = None
    after = {None: []}
    for token in order or ():
        if token in rows:
            anchor = token
        elif token in custom:
            after.setdefault(anchor, []).append(custom.pop(token))
    result = after[None]
    for token, row in rows.items():
        result.extend((row, *after.get(token, ())))
    return result + list(custom.values())


def fixed_proper(options, key):
    slug = options.get("special.rite")
    return bool(
        slug
        and (
            key == "proper_preface"
            or slug in ("burial", "marriage", "friday", "saturday", "vigil")
        )
    )
