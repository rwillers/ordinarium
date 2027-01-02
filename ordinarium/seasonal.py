"""Personal seasonal rules use a fixed copy of the selected template fields."""

from copy import deepcopy
import json
import uuid

from flask import g, redirect, render_template, request, url_for

from .auth_session import login_required
from .db import get_database_gateway
from .error_pages import render_error
from .order_1662_rules import align_copy
from .placements import placement_options, placement_title, source_token
from .planning_defaults import active_parish, template_choices
from .service_option_registry import SERVICE_OPTION_DEFINITIONS
from .service_copy import REUSABLE, COPY_FIELDS, _merge_tokens, placement_visibility

SEASONS = (
    "Advent",
    "Christmastide",
    "Epiphanytide",
    "Lent",
    "Holy Week",
    "Maundy Thursday",
    "Easter",
    "Ascension",
    "Pentecost",
    "Trinity Sunday",
    "Ordinary Time",
    "Christ the King",
)


def presets(db, owner):
    return [
        dict(json.loads(row["data"]), key=row["key"])
        for row in db.fetch_all(
            """select key,data from planning_library
            where user_id=? and kind='season' and (
                json_extract(data,'$.parish_id') is null or exists (
                    select 1 from parish_memberships m
                    join parishes p on p.id=m.parish_id
                    join users u on u.id=p.owner_id and u.deleted_at is null
                    where m.user_id=planning_library.user_id
                      and m.parish_id=json_extract(planning_library.data,'$.parish_id')
                      and m.status='active'
                )
            ) order by key""",
            (owner,),
        )
    ]


def snapshot(choices, fields):
    selected = {}
    if "custom" in fields:
        selected["custom_rows"] = choices["custom_rows"]
    if "service_option_values" in fields:
        selected["service_option_values"] = choices["service_option_values"]
    for field, key in (("order", "order_tokens"), ("enabled", "disabled_tokens")):
        if field in fields or "custom" in fields:
            selected[key] = [
                token
                for token in choices[key]
                if "custom" in fields or not token.startswith("custom:")
            ]
    return selected


def describe_option(k, v):
    definition = SERVICE_OPTION_DEFINITIONS.get(k, {})
    label = definition.get("label", k.replace("_", " "))
    value = next(
        (c["label"] for c in definition.get("choices", []) if c["value"] == v), v
    )
    return f"{label} — {value}"


def describe_custom(source, r):
    token = f"custom:{r['id']}"
    position = (
        source["order_tokens"].index(token) + 1
        if token in source["order_tokens"]
        else "End"
    )
    visible = "Hidden" if token in source["disabled_tokens"] else "Visible"
    return f"{position} · {visible} · {r['title']} — {r['text']}"


def describe(source, field, titles):
    if field == "service_option_values":
        return (
            " · ".join(describe_option(k, v) for k, v in source[field].items())
            or "Rite defaults"
        )
    if field == "custom":
        return (
            " · ".join(describe_custom(source, r) for r in source["custom_rows"])
            or "None"
        )
    tokens = source["order_tokens" if field == "order" else "disabled_tokens"]
    return " → ".join(
        placement_title(t, titles.get(source_token(t), t))
        for t in tokens
        if not t.startswith("custom:")
    ) or ("Rite order" if field == "order" else "None hidden")


def apply_season(db, row, rules, choice, titles):
    payload = row["payload"]
    matches = [
        r
        for r in rules
        if r["rite"] == payload["rite"] and r["season"] == payload["season"]
    ]
    if not row["meta"].get("template_id"):
        return
    row["rules"] = [(r["key"], r["name"]) for r in matches]
    if choice == "off":
        row["preset"] = "off"
        return
    if not choice and len(matches) == 1:
        choice = matches[0]["key"]
    if not choice and not matches:
        return
    rule = next((r for r in matches if r["key"] == choice), None)
    if not rule:
        row["errors"].append("Choose one seasonal preset or keep the base template.")
        return
    row["preset"] = choice
    row["meta"]["preset_name"] = rule["name"]
    base = row["source"]
    source = deepcopy(base)
    overlay = rule["configuration"]
    fields = rule["fields"]
    for field, key in (("order", "order_tokens"), ("enabled", "disabled_tokens")):
        standard = overlay if field in fields else base
        positions = overlay if "custom" in fields else base
        source[key] = _merge_tokens(
            db, payload["rite"], standard[key], positions[key], None, field == "order"
        )
    source["disabled_tokens"] = placement_visibility(
        source["order_tokens"], source["disabled_tokens"]
    )
    if "custom" in fields:
        source["custom_rows"] = overlay["custom_rows"]
    if "service_option_values" in fields:
        source["service_option_values"].update(overlay["service_option_values"])
    if "service_option_values" in source:
        source["service_option_values"] = placement_options(
            source["order_tokens"], source["service_option_values"]
        )
    if "order" in fields and "service_option_values" in source:
        source["disabled_tokens"], source["service_option_values"] = align_copy(
            base["order_tokens"],
            source["order_tokens"],
            source["disabled_tokens"],
            source["service_option_values"],
            fields,
        )
    row["source"] = source
    row["changes"] = [
        (COPY_FIELDS[k], describe(base, k, titles), describe(source, k, titles))
        for k in fields
    ]


def register_seasonal(bp):
    @bp.route("/services/presets", methods=["GET", "POST"])
    @login_required
    def seasonal_presets():
        db = get_database_gateway()
        owner = g.user["id"]
        choices = template_choices(db, owner)
        if request.method == "POST":
            form = request.form
            if form.get("remove"):
                db.execute(
                    "delete from planning_library where kind='season' and user_id=? and key=?",
                    (owner, form["remove"]),
                )
            else:
                template = next(
                    (c for c in choices if c["id"] == form.get("template_id")), None
                )
                fields = form.getlist("fields")
                season = form.get("season")
                name = form.get("name", "").strip()
                if (
                    not template
                    or not fields
                    or not set(fields).issubset(REUSABLE)
                    or season not in SEASONS
                    or not 0 < len(name) <= 80
                ):
                    return render_error(
                        "Name the preset and choose a season, template and fields.", 400
                    )
                rule = dict(
                    parish_id=(
                        active_parish(db, owner)["id"] if template["parish"] else None
                    ),
                    name=name,
                    rite=template["rite"],
                    season=season,
                    fields=fields,
                    configuration=snapshot(
                        json.loads(template["configuration"]), fields
                    ),
                )
                db.execute(
                    "insert into planning_library(user_id,kind,key,data) values (?,'season',?,?)",
                    (owner, uuid.uuid4().hex, json.dumps(rule)),
                )
            return redirect(url_for("main.seasonal_presets"))
        return render_template(
            "seasonal.html", seasons=SEASONS, choices=choices, rules=presets(db, owner)
        )
