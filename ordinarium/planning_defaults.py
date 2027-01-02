"""Resolve reusable defaults without granting access to a planner's source services."""

import json
import uuid
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .placements import is_stock_token
from .plan_tokens import parse_json_object
from .service_copy import template_configuration
from .service_option_registry import (
    SERVICE_OPTION_DEFINITIONS,
    is_valid_service_option_value,
)
from .user_settings import TIME_PATTERN

# Include in the write itself. Ownership or preferred defaults can change
# after the form has been checked and before SQLite or D1 applies it.
ACTIVE_OWNER = """exists(select 1 from parishes p join parish_memberships m
    on p.id=m.parish_id and p.owner_id=m.user_id
    where p.id=? and p.owner_id=? and m.status='active')"""

FIELDS = (
    "time",
    "zone",
    "location",
    "export_format",
    "pco_service_type_id",
    "pco_plan_template_id",
)


def check_zone(zone):
    if zone:
        try:
            ZoneInfo(zone)
        except (ValueError, ZoneInfoNotFoundError):
            raise ValueError("Choose a time zone such as America/New_York.") from None
    return zone


def personal_settings(db, owner):
    row = db.fetch_one(
        """select u.default_service_time, l.data from users u left join planning_library l
           on l.user_id=u.id and l.kind='preferences' and l.key='service'
           where u.id=?""",
        (owner,),
    )
    return {"time": row["default_service_time"], **parse_json_object(row["data"])}


def active_parish(db, owner):
    return db.fetch_one(
        """select p.* from parishes p join parish_memberships m on m.parish_id=p.id
           join users u on u.id=p.owner_id and u.deleted_at is null
           where m.user_id=? and m.status='active'""",
        (owner,),
    )


def template_choices(db, owner):
    rows = db.fetch_all(
        """
        select id,name,rite,is_default,configuration,0 as parish from service_templates where user_id=?
        union all
        select t.id,t.name,t.rite,1,t.configuration,1 from parish_templates t
        join parishes p on p.id=t.parish_id
        join users u on u.id=p.owner_id and u.deleted_at is null
        join parish_memberships m on m.parish_id=t.parish_id
        where m.user_id=? and m.status='active'
        order by rite,parish,name""",
        (owner, owner),
    )
    personal_defaults = {
        row["rite"] for row in rows if not row["parish"] and row["is_default"]
    }
    result = []
    for row in rows:
        item = dict(row)
        if item["parish"] and item["rite"] in personal_defaults:
            item["is_default"] = 0
        item["settings"] = json.loads(item["configuration"]).get("settings", {})
        result.append(item)
    return result


def _resolve(choices, preferences, parish, rite, template_id):
    compatible = [item for item in choices if item["rite"] == rite]
    if template_id is None:
        selected = next((item for item in compatible if item["is_default"]), None)
    else:
        selected = next(
            (item for item in compatible if item["id"] == template_id), None
        )
        if template_id and not selected:
            raise ValueError("Template not found for this rite.")
    shared = next((item["settings"] for item in compatible if item["parish"]), {})
    layers = [("Application", {"export_format": "pdf"})]
    if parish:
        layers.append(("Parish", {"zone": parish["zone"], **shared}))
    personal = {"zone": preferences.get("zone") if not parish else None}
    if not preferences.get("inherit_time") or not shared.get("time"):
        personal["time"] = preferences["time"]
    layers.append(("Personal", personal))
    if selected:
        settings = dict(selected["settings"])
        if template_id is None:
            settings.pop("time", None)
            if selected["parish"]:
                settings = {}
        layers.append(("Template", settings))
    values, sources = {}, {}
    for label, layer in layers:
        for key in FIELDS:
            if layer.get(key):
                if key == "pco_service_type_id":
                    values.pop("pco_plan_template_id", None)
                    sources.pop("pco_plan_template_id", None)
                values[key] = layer[key]
                sources[key] = label
    if not values.get("zone"):
        values.pop("time", None)
        sources.pop("time", None)
    source = None
    if selected:
        source = json.loads(selected["configuration"])
        values.update(
            template_id=selected["id"], template_name=selected["name"], original=source
        )
    return source, values, sources


def resolve_defaults(db, owner, rite, template_id=None):
    """None suggests the default. An empty string requests a blank starting point."""
    return _resolve(
        template_choices(db, owner),
        personal_settings(db, owner),
        active_parish(db, owner),
        rite,
        template_id,
    )[:2]


def preview_choices(choices, preferences, parish, rites):
    def preview(rite, key):
        source, values, sources = _resolve(choices, preferences, parish, rite, key)
        return {
            "values": {k: v for k, v in values.items() if k in FIELDS},
            "sources": sources,
            "templateTime": (
                (source or {}).get("settings", {}).get("time") if key else None
            ),
        }

    return {
        rite: {
            "suggested": preview(rite, None),
            "blank": preview(rite, ""),
            **{
                item["id"]: preview(rite, item["id"])
                for item in choices
                if item["rite"] == rite
            },
        }
        for rite in rites
    }


def resolve_request_defaults(db, owner, rite, form):
    key = ""
    if form.get("mode") == "template":
        key = form.get("template_id")
        if not key:
            raise ValueError("Select a template.")
        if form.get("template_suggested") == "1":
            key = None
    source, metadata = resolve_defaults(db, owner, rite, key)
    if key is None and metadata.get("template_id") != form.get("template_id"):
        raise ValueError("The default template changed. Choose a template again.")
    for field in ("time", "zone", "location", "fold", "export_format"):
        if field in form:
            metadata[field] = form[field].strip()
    if metadata.get("export_format") not in ("pdf", "docx"):
        raise ValueError("Choose PDF or Word.")
    return source, metadata


def template_settings(form):
    result = {key: form[key].strip() for key in FIELDS if form.get(key, "").strip()}
    check_zone(result.get("zone"))
    if result.get("time") and not TIME_PATTERN.fullmatch(result["time"]):
        raise ValueError("Choose a valid service time.")
    if len(result.get("location", "")) > 100:
        raise ValueError("Use a location of 100 characters or fewer.")
    if result.get("export_format", "pdf") not in ("pdf", "docx"):
        raise ValueError("Choose PDF or Word.")
    if result.get("pco_plan_template_id") and not result.get("pco_service_type_id"):
        raise ValueError("Choose a Planning Center service type first.")
    return result


def parish_snapshot(configuration, template_id):
    # Re-key personal custom references within this immutable copy.
    snapshot = template_configuration(configuration)
    # Free-text option fields include intercessions for named individuals.
    # Only share recognized catalogue choices and reviewed custom elements.
    snapshot["service_option_values"] = {
        key: value
        for key, value in snapshot["service_option_values"].items()
        if (
            key == "special.lessons"
            or SERVICE_OPTION_DEFINITIONS.get(key, {}).get("input_type") != "text"
        )
        and isinstance(value, (str, list))
        and (
            isinstance(value, str)
            or SERVICE_OPTION_DEFINITIONS.get(key, {}).get("input_type")
            == "multi_select"
        )
        and is_valid_service_option_value(snapshot["service"]["rite"], key, value)
    }
    ids = {}
    for row in snapshot["custom_rows"]:
        # Opaque per-template origins cannot collide with private numeric IDs
        # or unrelated parish defaults. Republishing keeps the same lineage.
        opaque = uuid.uuid5(
            uuid.NAMESPACE_URL, f"ordinarium:{template_id}:{row['id']}"
        ).hex
        ids[f"custom:{row['id']}"] = f"custom:{opaque}"
        row["id"] = opaque
        row.pop("origin", None)
    # Keep only the active rite’s known anchors. Free-form tokens must not
    # cross into a parish snapshot, even when their prefix looks valid.
    from .special import module

    options = snapshot["service_option_values"]
    anchors = set()
    if slug := options.get("special.rite"):
        anchors = {
            f"special:{slug}:{part[0]}"
            for part in module(slug).sequence(options)
            if isinstance(part, tuple)
        }
    for key in ("order_tokens", "disabled_tokens"):
        snapshot[key] = [
            ids.get(t, t)
            for t in snapshot[key]
            if t in ids
            or t in anchors
            or is_stock_token(t, snapshot["service"]["rite"])
        ]
    snapshot["settings"] = {
        k: v for k, v in configuration.get("settings", {}).items() if k in FIELDS
    }
    return snapshot
