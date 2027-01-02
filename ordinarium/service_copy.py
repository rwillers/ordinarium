import json

from .infrastructure import DatabaseStatement
from .office_plan import ROLES
from .passion import NAMES
from .pastoral import anonymous, PREFIX
from .placements import PLACEMENTS, EXHORTATION, placement_options
from .order_1662_rules import align_copy, remember
from .planning_time import read_metadata
from .plan_tokens import parse_json_object, parse_plan_tokens
from .service_defaults import DEFAULT_RITE
from .service_store import (
    blank_service_payload,
    service_insert_statement,
    service_update_statement,
)


def load_service_copy_source(db, source_id, user_id):
    if not source_id:
        return None
    source = db.fetch_one(
        """
        select
          id,
          title,
          service_date,
          season,
          observance_handle,
          rite,
          text_order,
          text_disabled,
          lesson_overrides,
          offertory_sentence_id,
          proper_overrides,
          json_extract(planning_metadata, '$.origins') as custom_origins,
          service_option_values
        from services
        where id=? and user_id=? limit 1
        """,
        (source_id, user_id),
    )
    if not source:
        return None
    custom_rows = db.fetch_all(
        """
        select id, title, text, created_at
        from service_custom_elements
        where service_id=? and user_id=?
        order by created_at, id
        """,
        (source_id, user_id),
    )
    return {
        "service": dict(source),
        "custom_rows": [dict(row) for row in custom_rows],
        "order_tokens": parse_plan_tokens(source["text_order"]),
        "disabled_tokens": parse_plan_tokens(source["text_disabled"]),
        "lesson_overrides": parse_json_object(source["lesson_overrides"]),
        "offertory_sentence_id": source["offertory_sentence_id"],
        "proper_overrides": parse_json_object(source["proper_overrides"]),
        "service_option_values": parse_json_object(source["service_option_values"]),
    }


def service_copy_rite(source_copy):
    return source_copy["service"].get("rite") or DEFAULT_RITE


COPY_FIELDS = {
    "order": "Order of elements",
    "enabled": "Enabled and disabled elements",
    "service_option_values": "Liturgical options",
    "custom": "Custom elements",
    "lesson_overrides": "Lesson overrides",
    "proper_overrides": "Proper overrides",
    "offertory_sentence_id": "Offertory sentence",
}
REUSABLE = ("order", "enabled", "service_option_values", "custom")


def custom_origins(source):
    """Personal template rows carry their lineage through seasonal overlays."""
    origins = read_metadata(source["service"].get("custom_origins"))
    for row in source["custom_rows"]:
        if row.get("origin"):
            origins[f"custom:{row['id']}"] = row["origin"]
    return origins


def template_configuration(source):
    origins = custom_origins(source)
    rows = []
    for row in source["custom_rows"]:
        saved = {key: row[key] for key in ("id", "title", "text")}
        token = f"custom:{row['id']}"
        if token in origins:
            saved["origin"] = origins[token]
        rows.append(saved)
    return {
        "service": {"rite": service_copy_rite(source)},
        "order_tokens": source["order_tokens"],
        "disabled_tokens": source["disabled_tokens"],
        "service_option_values": {
            k: v
            for k, v in anonymous(source["service_option_values"]).items()
            if k
            not in (
                *("special." + name for name in NAMES),
                "office.first",
                "office.second",
                "office.psalm_selection",
                "office.holy_day",
            )
        },
        "custom_rows": rows,
    }


def create_service_from_copy(db, user_id, source_copy, base_payload, fields):
    payload = blank_service_payload(user_id, service_copy_rite(source_copy))
    payload.update(base_payload)
    new_service_id = db.allocate_id("services")
    db.batch(
        configuration_statements(
            db, user_id, source_copy, new_service_id, payload, fields, new=True
        )
    )
    return new_service_id


def _merge_tokens(db, rite, standard_tokens, positions, id_map, order):
    # Custom positions and visibility travel with their elements.
    standard = [t for t in standard_tokens if not t.startswith("custom:")]
    if (
        order
        and not standard_tokens
        and any(t.startswith("custom:") for t in positions)
    ):
        # Expand implicit rite order before inserting positioned custom elements.
        standard = (
            list(ROLES[rite])
            if rite in ROLES
            else [
                f"text:{row['id']}"
                for row in db.fetch_all(
                    "select id from texts where type='ordinarium' and filter_type='rite' and filter_content=? order by default_order",
                    (rite,),
                )
            ]
        )
    for index, token in enumerate(positions):
        if token.startswith("custom:"):
            mapped = id_map.get(token) if id_map is not None else token
            if mapped:
                standard.insert(index, mapped)
    return standard


def placement_visibility(order, disabled):
    """Only explicit placements require a matching position to exist."""
    return [t for t in disabled if t not in PLACEMENTS or t in order]


def configuration_statements(
    db, user_id, source, target_id, payload, fields, new=False
):
    prior_options = (
        {} if new else parse_json_object(payload.get("service_option_values"))
    )
    before = parse_plan_tokens(payload.get("text_order"))
    prior = remember(
        parse_plan_tokens(payload.get("text_disabled")),
        parse_json_object(payload.get("service_option_values")),
    )
    statements = []
    id_map = {}
    if "custom" in fields:
        if not new:
            statements.append(
                DatabaseStatement(
                    "delete from service_custom_elements where service_id=? and user_id=?",
                    (target_id, user_id),
                )
            )
        # Keep each insert within D1's 100 bound parameters.
        rows = source["custom_rows"]
        for start in range(0, len(rows), 20):
            chunk = rows[start : start + 20]
            values = []
            for row in chunk:
                custom_id = db.allocate_id("service_custom_elements")
                values.extend(
                    (custom_id, target_id, user_id, row["title"], row["text"])
                )
                id_map[f"custom:{row['id']}"] = f"custom:{custom_id}"
            statements.append(
                DatabaseStatement(
                    "insert into service_custom_elements (id, service_id, user_id, title, text) values "
                    + ", ".join(["(?, ?, ?, ?, ?)"] * len(chunk)),
                    values,
                )
            )

    for choice, column, tokens in (
        ("order", "text_order", "order_tokens"),
        ("enabled", "text_disabled", "disabled_tokens"),
    ):
        if choice in fields or "custom" in fields:
            target = parse_plan_tokens(payload[column])
            payload[column] = _merge_tokens(
                db,
                service_copy_rite(source),
                source[tokens] if choice in fields else target,
                source[tokens] if "custom" in fields else target,
                id_map if "custom" in fields else None,
                order=choice == "order",
            )
    # Order and visibility can be copied independently. Do not leave an
    # invisible setting that would hide a placement added in a future edit.
    if "order" in fields or "enabled" in fields:
        disabled = parse_plan_tokens(payload["text_disabled"])
        if any(token in PLACEMENTS for token in disabled):
            payload["text_disabled"] = placement_visibility(
                parse_plan_tokens(payload["text_order"]), disabled
            )
    for key in (
        "lesson_overrides",
        "offertory_sentence_id",
        "proper_overrides",
        "service_option_values",
    ):
        if key in fields:
            payload[key] = (
                {
                    **anonymous(source[key]),
                    **{k: v for k, v in prior_options.items() if k.startswith(PREFIX)},
                }
                if key == "service_option_values"
                else source[key]
            )
    if "order" in fields or "service_option_values" in fields:
        payload["service_option_values"] = placement_options(
            parse_plan_tokens(payload["text_order"]),
            parse_json_object(payload.get("service_option_values")),
        )
    after = parse_plan_tokens(payload.get("text_order"))
    if "order" in fields and (EXHORTATION in before) != (EXHORTATION in after):
        metadata = read_metadata(payload.get("planning_metadata"))
        payload["text_disabled"], payload["service_option_values"] = align_copy(
            before,
            after,
            parse_plan_tokens(payload["text_disabled"]),
            payload["service_option_values"],
            fields,
            metadata.get("before1662"),
        )
        if not new:
            # Preserve this destination's own pre-preset choices, never the source's.
            statements.append(
                DatabaseStatement(
                    "update services set planning_metadata=json_patch(coalesce(planning_metadata,'{}'),?) where id=? and user_id=?",
                    (
                        json.dumps(
                            {"before1662": prior if EXHORTATION in after else None}
                        ),
                        target_id,
                        user_id,
                    ),
                )
            )
    origins = custom_origins(source)
    remapped = {
        new_token: origins.get(old_token, old_token)
        for old_token, new_token in id_map.items()
    }
    if new:
        metadata = read_metadata(payload.get("planning_metadata"))
        if metadata or id_map:
            metadata["origins"] = remapped
            payload["planning_metadata"] = metadata
        statements.insert(0, service_insert_statement(target_id, payload))
    else:
        statements.append(
            service_update_statement(
                target_id, payload, origins=remapped if "custom" in fields else None
            )
        )
    return statements
