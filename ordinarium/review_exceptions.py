"""Review local choices and the exact payload a Planning Center publish would send."""

from datetime import date
from hashlib import sha256
import json

from .db import get_database_gateway
from .pco_store import list_service_pco_item_links
from .pco_sync import _load_service_plan, build_pco_item_payloads
from .plan_tokens import parse_json_object
from .reading_choices import available_choices, reading_label, selections
from .text_library import _citation

PROPER_LABELS = {
    "collect_of_the_day": "Collect of the day",
    "proper_preface": "Proper preface",
    "offertory_sentence": "Offertory sentence",
}


def _finding(service_id, key, message, *inputs, kind="warning"):
    encoded = json.dumps([service_id, key, kind, *inputs], sort_keys=True).encode()
    return dict(
        key=key,
        message=message,
        kind=kind,
        local=True,
        fingerprint=sha256(encoded).hexdigest(),
    )


def _overrides(record):
    lessons = parse_json_object(record["lesson_overrides"])
    values = {
        k: v.strip()
        for k, v in lessons.items()
        if not k.startswith("_") and isinstance(v, str) and v.strip()
    }
    for key, item in selections(lessons).items():
        if not isinstance(item, dict):
            continue
        if item.get("mode") == "omit":
            values.pop(key, None)
        elif item.get("citation"):
            values[key] = item["citation"]
    settings = parse_json_object(dict(record).get("service_option_values"))
    for key, name in (
        ("lesson_1", "first"),
        ("lesson_2", "second"),
        ("psalm", "psalm_selection"),
    ):
        if settings.get("office." + name):
            values[key] = settings["office." + name]
    proper = parse_json_object(record["proper_overrides"])
    for key in ("collect_of_the_day", "proper_preface"):
        if proper.get(key):
            values[key] = str(proper[key])
    if record["offertory_sentence_id"]:
        values["offertory_sentence"] = str(record["offertory_sentence_id"])
    return values


def _retained(db, service_id, owner_id, current, values):
    # Walk the undo chain only while the same choices are present. A newly
    # added choice after a date change must not inherit an earlier warning.
    if not current or not values:
        return {}
    history = db.fetch_all(
        """select json_extract(snapshot,'$.service_date') as day,
        json_extract(snapshot,'$.service_option_values') as service_option_values,
        json_extract(snapshot,'$.lesson_overrides') as lesson_overrides,
        json_extract(snapshot,'$.proper_overrides') as proper_overrides,
        json_extract(snapshot,'$.offertory_sentence_id') as offertory_sentence_id
        from service_history where service_id=? and user_id=? and kind='undo'
        order by id desc limit 50""",
        (service_id, owner_id),
    )
    retained = dict(values)
    for previous in history:
        before = _overrides(previous)
        retained = {key: v for key, v in retained.items() if before.get(key) == v}
        if not retained:
            break
        if previous["day"] and previous["day"] != current:
            return dict.fromkeys(retained, previous["day"])
    return {}


def _published(db, service_id, owner_id):
    # Publication links may have been partially updated on an interrupted
    # publish. Never claim an attempted publish succeeded or fetched live data.
    link = db.fetch_one(
        """select pco_service_type_id,pco_plan_id,last_sync_status from service_pco_links l
        join services s on s.id=l.service_id where s.id=? and s.user_id=?""",
        (service_id, owner_id),
    )
    if not link:
        return None
    saved, items = _load_service_plan(service_id, owner_id)
    if not saved:
        return None
    outgoing = [
        (p["token"], p["position"], p["content_hash"])
        for p in build_pco_item_payloads(items)
    ]
    previous = [
        (p["ordinarium_token"], p["last_position"], p["last_content_hash"])
        for p in list_service_pco_item_links(service_id, db)
    ]
    if link["last_sync_status"] == "failed":
        message = "The last Planning Center publication failed. Review the plan before trying again."
    elif not previous and not link["last_sync_status"]:
        message = (
            "This service is linked to Planning Center but hasn’t been published yet."
        )
    elif previous == outgoing:
        return None
    else:
        message = "The liturgy has unpublished changes. Review the items and their order before publishing to Planning Center."
    return _finding(
        service_id, "pco", message, dict(link), previous, outgoing, kind="info"
    )


def exceptions(service_id, owner_id, service, data, rows):
    if not service or not owner_id or service["user_id"] != owner_id:
        return []
    db = get_database_gateway()
    day = service["service_date"]
    handle = service["observance_handle"]
    values = _overrides(data)
    saved_choices = selections(data["lesson_overrides"])
    retained = _retained(db, service_id, owner_id, day, values)
    from .offices import OFFICES, appointed

    if service["rite"] in OFFICES:
        try:
            refs = (
                appointed(
                    service["rite"],
                    date.fromisoformat(day),
                    data["service_option_values"],
                    handle,
                )
                if day and values
                else {}
            )
        except ValueError:
            refs = {}
        choices = {key: [dict(long=ref, short=None)] for key, ref in refs.items()}
    else:
        choices = (
            available_choices(day, handle)
            if values.keys() - PROPER_LABELS.keys()
            else {}
        )
    issues = []
    for key, value in sorted(values.items()):
        prior = retained.get(key)
        allowed = []
        label = PROPER_LABELS.get(key) or reading_label(key)
        details = []
        if prior:
            try:
                old_date = date.fromisoformat(prior).strftime("%A, %B %-d, %Y")
            except (ValueError, TypeError):
                old_date = "the previous date"
            details.append(f"This choice was kept from {old_date}.")
        if key not in PROPER_LABELS:
            allowed = list(
                dict.fromkeys(
                    c
                    for item in choices.get(key, [])
                    for c in (item["long"], item["short"])
                    if c
                )
            )
            normalized = _citation(value)
            if value not in allowed and not (
                normalized
                and any(normalized == _citation(option) for option in allowed)
            ):
                if allowed:
                    details.append(
                        f"{value} differs from the lectionary. The appointed reading is {allowed[0]}."
                    )
                else:
                    details.append(
                        f"No appointed reading matches {value} for this service."
                    )
        if details:
            issues.append(
                _finding(
                    service_id,
                    key,
                    f"{label} · " + " ".join(details),
                    day,
                    handle,
                    value,
                    saved_choices.get(key),
                    prior,
                    allowed,
                )
            )
    publication = _published(db, service_id, owner_id)
    if publication:
        issues.append(publication)
    return issues
