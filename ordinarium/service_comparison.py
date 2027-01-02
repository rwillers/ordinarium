from .reading_choices import selections, reading_label

"""Read-only comparisons of two services or a template on the same date."""

import html
import re
from collections import Counter
from difflib import SequenceMatcher

from flask import abort, g, render_template, request

from .auth_session import login_required
from .db import get_database_gateway
from .placements import placement_title, role_for, source_token
from .plan_items import build_plan_items
from .plan_tokens import parse_plan_tokens
from .planning_defaults import resolve_defaults, template_choices
from .planning_time import read_metadata
from .service_copy import custom_origins
from .service_formatting import full_date
from .service_option_registry import SERVICE_OPTION_DEFINITIONS
from .service_store import load_service_for_text
from .text_overrides import load_user_text_overrides
from .text_rendering import build_rendered_ordinaries


def _service(db, owner, service_id):
    saved, data = load_service_for_text(service_id, owner)
    if not saved:
        abort(404)
    row = db.fetch_one(
        "select planning_metadata from services where id=? and user_id=?",
        (service_id, owner),
    )
    if not row:
        abort(404)
    return dict(
        id=service_id,
        saved=saved,
        data=data,
        metadata=read_metadata(row["planning_metadata"]),
    )


def _template(service, source):
    # Use the service's liturgical context, never its private custom rows
    # or explicit replacements. A comparison creates no temporary service.
    return dict(
        id=None,
        saved={
            **service["saved"],
            "rite": source["service"]["rite"],
            "text_order": source["order_tokens"],
            "text_disabled": source["disabled_tokens"],
        },
        data={
            **service["data"],
            "lesson_overrides": {},
            "proper_overrides": {},
            "offertory_sentence_id": None,
            "service_option_values": source["service_option_values"],
        },
        metadata={"origins": custom_origins(source)},
        custom=source["custom_rows"],
    )


def _render(side, overrides, other, context=None):
    saved = side["saved"]
    data = side["data"]
    if context:
        saved = {
            **saved,
            "service_date": context["saved"]["service_date"],
            "season": context["saved"]["season"],
        }
        data = {**data, "observance_handle": context["data"]["observance_handle"]}
    owner = data["owner_user_id"]
    rows = build_plan_items(
        side["id"],
        saved["rite"],
        parse_plan_tokens(saved["text_order"]),
        parse_plan_tokens(saved["text_disabled"]),
        user_id=owner,
        overrides_by_text_id=overrides,
        options=data.get("service_option_values"),
        custom_rows=side.get("custom"),
    )
    rendered = build_rendered_ordinaries(
        side["id"],
        saved,
        data,
        user_id=owner,
        link_lesson_references=False,
        reading_destination="comparison",
        overrides_by_text_id=overrides,
        stable_choices=True,
        prepared_items=rows,
    )
    by_token = {r["token"]: r for r in rendered or []}
    origins = side["metadata"].get("origins", {})
    other_origins = other["metadata"].get("origins", {})
    output = {}
    for item in rows:
        token = item["token"]
        title = item["detailed_title"] or item["title"]
        if item["type"] == "custom":
            # A legacy template (or a service made from it) may only
            # remember the copied row ID. Its source knows the earlier ID.
            origin = origins.get(token, token)
            key = ("custom", other_origins.get(origin, origin))
            text = item["text"]
        else:
            # Pair equivalent roles across rites without merging two placements
            # of the same prayer or relying on headings to be unique.
            source = source_token(token)
            role = role_for(token) or token
            key = ("ordinary", role if token == source else token)
            title = placement_title(token, title)
            active = by_token.get(token)
            if active and role == "law":
                title = active["title"]
            text = (
                html.unescape(re.sub(r"<[^>]+>", "", active["text"])) if active else ""
            )
        output[key] = dict(title=title, text=text or "", disabled=item["disabled"])
    return output


def _marked(a, b):
    # Avoid quadratic work on long custom texts.
    if len(a) + len(b) > 12000:
        return [[(False, a)], [(False, b)]]
    words = [re.findall(r"\s+|\w+|[^\s\w]", value) for value in (a, b)]
    sides = [[], []]
    for op, i, j, k, l in SequenceMatcher(None, *words).get_opcodes():
        for n, span in enumerate((words[0][i:j], words[1][k:l])):
            if span:
                sides[n].append((op != "equal", "".join(span)))
    return sides


def _option(value, definition):
    choices = {c["value"]: c["label"] for c in definition.get("choices", [])}
    if value is None:
        return "Default"
    values = value if isinstance(value, list) else [value]
    return ", ".join(choices.get(item, str(item)) for item in values)


def _settings(side):
    data = side["data"]
    settings = {"Rite": side["saved"]["rite"]}
    for key, value in data["service_option_values"].items():
        definition = SERVICE_OPTION_DEFINITIONS.get(key, {})
        settings[definition.get("label", key)] = _option(value, definition)
    labels = {
        "lesson_1": "First lesson",
        "lesson_2": "Second lesson",
        "psalm": "Psalm",
        "gospel": "Gospel",
        "collect_of_the_day": "Collect",
        "proper_preface": "Preface",
        "offertory_sentence_id": "Offertory sentence",
    }
    explicit = {**data["lesson_overrides"], **data["proper_overrides"]}
    if data["offertory_sentence_id"]:
        explicit["offertory_sentence_id"] = data["offertory_sentence_id"]
    explicit.pop("_readings", None)
    for key, choice in selections(data["lesson_overrides"]).items():
        explicit.pop(key, None)
        label = reading_label(key)
        settings[label + " selection"] = (
            "Omitted"
            if choice["mode"] == "omit"
            else " · ".join(
                [
                    choice["citation"],
                    choice["source"].replace("_", " "),
                    choice["display"],
                ]
            )
        )
    for key, value in explicit.items():
        if key not in data["lesson_overrides"]:
            row = get_database_gateway().fetch_one(
                "select text from texts where id=?", (value,)
            )
            value = row["text"] if row else "Unavailable choice"
        settings[labels.get(key, key) + " override"] = value
    return settings


def _compare(left, right, owner):
    groups = {
        "Order and visibility": [],
        "Options and overrides": [],
        "Wording": [],
        "Date and seasonal changes": [],
    }

    def add(group, title, a, b):
        if a != b:
            groups[group].append(
                dict(title=title, columns=_marked(str(a or "—"), str(b or "—")))
            )

    a, b = _settings(left), _settings(right)
    for name in sorted(a.keys() | b.keys()):
        add(
            "Options and overrides",
            name,
            a.get(name, "Default"),
            b.get(name, "Default"),
        )

    changed_date = False
    for field, label in (
        ("service_date", "Service date"),
        ("season", "Season"),
        ("observance_handle", "Observance"),
    ):
        x, y = left["saved"][field], right["saved"][field]
        if x != y:
            changed_date = True
            if field == "service_date":
                x, y = full_date(x), full_date(y)
            add("Date and seasonal changes", label, x, y)
    overrides = load_user_text_overrides(owner)
    one, two = _render(left, overrides, right), _render(right, overrides, left)
    # Hold every other choice fixed to distinguish calendar-driven wording
    # from a planner's edits, including when both have changed.
    adjusted = _render(left, overrides, right, context=right) if changed_date else one
    common = one.keys() & two.keys()
    ranks = [
        {k: i for i, k in enumerate(k for k in rows if k in common)}
        for rows in (one, two)
    ]
    positions = [{k: i for i, k in enumerate(rows, 1)} for rows in (one, two)]
    counts = [Counter(r["title"] for r in rows.values()) for rows in (one, two)]
    for key in dict.fromkeys([*one, *two]):
        x, y = one.get(key), two.get(key)
        title = (x or y)["title"]
        if not x or not y:
            uncertain = key[0] == "custom" and (
                all(c[title] for c in counts) or any(c[title] > 1 for c in counts)
            )
            label = title + (" · Uncertain match" if uncertain else " · Unmatched")

            def state(row, index):
                if not row:
                    return "Absent"
                return f"Position {positions[index][key]} · " + (
                    "Disabled" if row["disabled"] else "Enabled"
                )

            add("Order and visibility", label, state(x, 0), state(y, 1))
            if key[0] == "custom":
                add("Wording", label, (x or {}).get("text"), (y or {}).get("text"))
            continue
        if ranks[0][key] != ranks[1][key]:
            add(
                "Order and visibility",
                title,
                f"Position {positions[0][key]}",
                f"Position {positions[1][key]}",
            )
        add(
            "Order and visibility",
            title,
            "Disabled" if x["disabled"] else "Enabled",
            "Disabled" if y["disabled"] else "Enabled",
        )
        if key[0] == "custom":
            add("Wording", title + " · Title", x["title"], y["title"])
        elif x["disabled"] or y["disabled"]:
            continue
        group = (
            "Date and seasonal changes"
            if adjusted[key]["text"] == y["text"] and changed_date
            else "Wording"
        )
        add(group, title, x["text"], y["text"])
    return {name: rows for name, rows in groups.items() if rows}


def register_service_comparison(bp):
    @bp.get("/services/compare")
    @login_required
    def compare_services():
        owner = g.user["id"]
        db = get_database_gateway()
        rows = db.fetch_all(
            """select id,title,service_date,rite,
            json_extract(planning_metadata,'$.time') as time,
            json_extract(planning_metadata,'$.location') as location
            from services where user_id=? order by service_date desc,time,id""",
            (owner,),
        )
        choices = {}
        for row in rows:
            choices[row["id"]] = " · ".join(
                v
                for v in [
                    full_date(row["service_date"]),
                    row["time"],
                    row["location"],
                    row["title"],
                    row["rite"],
                    f"#{row['id']}",
                ]
                if v
            )
        selected = request.args.get("service_id", type=int)
        against = request.args.get("against", "")
        templates = template_choices(db, owner)
        groups = None
        target = None
        if selected is not None:
            if selected not in choices:
                abort(404)
            left = _service(db, owner, selected)
            meta = left["metadata"]
            if not against and meta.get("original"):
                against = "original"
            if against == "original" and meta.get("original"):
                target = "Original template · " + (
                    meta.get("template_name") or "At creation"
                )
                right = _template(left, meta["original"])
            elif against.startswith("service:"):
                try:
                    other = int(against.removeprefix("service:"))
                except ValueError:
                    abort(400)
                if other not in choices:
                    abort(404)
                right = _service(db, owner, other)
                target = choices[other]
            elif against.startswith("template:"):
                template_id = against.removeprefix("template:")
                choice = next((t for t in templates if t["id"] == template_id), None)
                if not choice:
                    abort(404)
                source, _ = resolve_defaults(db, owner, choice["rite"], template_id)
                target = "Current template · " + choice["name"]
                right = _template(left, source)
            if target:
                groups = _compare(left, right, owner)
        return render_template(
            "compare_services.html",
            choices=choices,
            templates=templates,
            selected=selected,
            against=against,
            target=target,
            groups=groups,
        )
