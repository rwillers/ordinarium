from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, time, timedelta, timezone
from html.parser import HTMLParser

from flask import current_app

from .db import get_gateway_connection
from .plan_tokens import parse_json_object
from .pco_client import api_request, list_all_pages, PcoApiError
from .pco_store import (
    clear_service_pco_item_links,
    delete_service_pco_item_link,
    list_service_pco_item_links,
    upsert_service_pco_item_link,
)
from .text_rendering import build_rendered_ordinaries


class PcoSyncError(RuntimeError):
    pass


_OPERATION_MARKER_RE = re.compile(r"<!--ordinarium-operation:([a-f0-9]{64})-->")


def _pco_item_operation_marker(service_id, token):
    stable = json.dumps(
        {"service_id": int(service_id), "token": str(token)},
        sort_keys=True,
        separators=(",", ":"),
    )
    return f"<!--ordinarium-operation:{hashlib.sha256(stable.encode()).hexdigest()}-->"


def _marked_pco_item_payload(service_id, item_payload):
    payload = item_payload["payload"]
    attributes = payload["data"]["attributes"]
    marker = _pco_item_operation_marker(service_id, item_payload["token"])
    details = attributes.get("html_details") or ""
    if marker not in details:
        attributes["html_details"] = f"{details}{marker}"
    return payload, marker


def _remote_pco_item_marker(item):
    details = (item.get("attributes") or {}).get("html_details") or ""
    match = _OPERATION_MARKER_RE.search(details)
    return match.group(0) if match else None


def _load_service_plan(service_id, user_id):
    db = get_gateway_connection()
    saved = db.execute(
        """
        select
          services.id,
          services.revision,
          services.planning_metadata,
          services.user_id,
          services.rite,
          services.text_order,
          services.text_disabled,
          services.season,
          services.service_date,
          services.observance_handle,
          services.lesson_overrides,
          services.offertory_sentence_id,
          services.proper_overrides,
          services.service_option_values,
          users.default_bible_translation as owner_translation, users.greeting_response_form as owner_greeting_response_form
        from services
        left join users on users.id=services.user_id
        where services.id=? and services.user_id=?
        limit 1
        """,
        (service_id, user_id),
    ).fetchone()
    if not saved:
        return None, []
    saved_data = {
        "owner_user_id": saved["user_id"],
        "default_bible_translation": saved["owner_translation"],
        "observance_handle": saved["observance_handle"],
        "lesson_overrides": parse_json_object(saved["lesson_overrides"]),
        "offertory_sentence_id": saved["offertory_sentence_id"],
        "proper_overrides": parse_json_object(saved["proper_overrides"]),
        "service_option_values": parse_json_object(saved["service_option_values"]),
        "greeting_response_form": saved["owner_greeting_response_form"],
    }
    ordinaries = build_rendered_ordinaries(
        service_id,
        saved,
        saved_data,
        user_id=user_id,
        link_lesson_references=False,
        reading_destination="pco",
        stable_choices=True,
    )
    return saved, ordinaries or []


def build_pco_item_payloads(items):
    payloads = []
    for position, item in enumerate(items):
        title = item.get("detailed_title") or item.get("title") or "Untitled"
        text = item.get("text") or ""
        html_details = _render_markdown_html(
            text,
            user_authored=(
                item.get("type") == "custom" or bool(item.get("house_use_applied"))
            ),
        )
        attributes = {
            "title": title,
            "html_details": html_details,
        }
        content_hash = _pco_item_content_hash(attributes)
        payloads.append(
            {
                "token": item.get("token"),
                "position": position,
                "content_hash": content_hash,
                "payload": {
                    "data": {
                        "type": "Item",
                        "attributes": attributes,
                    },
                },
            }
        )
    return payloads


def _pco_item_content_hash(attributes):
    normalized = json.dumps(
        {
            "title": attributes.get("title") or "",
            "html_details": attributes.get("html_details") or "",
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _render_markdown_html(value, user_authored=False):
    if not value:
        return ""
    filter_name = "markdown_user" if user_authored else "markdown"
    markdown_filter = current_app.jinja_env.filters.get(filter_name)
    if not markdown_filter:
        return value
    rendered = str(markdown_filter(value))
    if user_authored:
        return rendered
    return _strip_pre_code_tags(rendered)


class _StripPreCodeTags(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self._parts = []

    def handle_starttag(self, tag, attrs):
        if tag in {"pre", "code"}:
            return
        attr_text = ""
        if attrs:
            attr_text = " " + " ".join(
                f'{name}="{value}"' for name, value in attrs if value is not None
            )
        self._parts.append(f"<{tag}{attr_text}>")

    def handle_endtag(self, tag):
        if tag in {"pre", "code"}:
            return
        self._parts.append(f"</{tag}>")

    def handle_startendtag(self, tag, attrs):
        if tag in {"pre", "code"}:
            return
        attr_text = ""
        if attrs:
            attr_text = " " + " ".join(
                f'{name}="{value}"' for name, value in attrs if value is not None
            )
        self._parts.append(f"<{tag}{attr_text} />")

    def handle_data(self, data):
        self._parts.append(data)

    def handle_entityref(self, name):
        self._parts.append(f"&{name};")

    def handle_charref(self, name):
        self._parts.append(f"&#{name};")

    def get_html(self):
        return "".join(self._parts)


def _strip_pre_code_tags(value):
    parser = _StripPreCodeTags()
    parser.feed(value)
    parser.close()
    return parser.get_html()


def list_service_types(base_url, access_token):
    def fetch_page(next_url=None):
        return api_request(
            "GET",
            base_url,
            next_url or "/services/v2/service_types",
            access_token,
            absolute_url=bool(next_url),
        )

    return list_all_pages(fetch_page)


def list_plan_templates(base_url, access_token, service_type_id):
    path = f"/services/v2/service_types/{service_type_id}/plan_templates"

    def fetch_page(next_url=None):
        return api_request(
            "GET",
            base_url,
            next_url or path,
            access_token,
            absolute_url=bool(next_url),
        )

    return list_all_pages(fetch_page)


def list_plan_items(base_url, access_token, service_type_id, plan_id):
    path = f"/services/v2/service_types/{service_type_id}/plans/{plan_id}/items"

    def fetch_page(next_url=None):
        return api_request(
            "GET",
            base_url,
            next_url or path,
            access_token,
            absolute_url=bool(next_url),
        )

    return list_all_pages(fetch_page)


def list_plans_for_date(base_url, access_token, service_type_id, service_date):
    path = f"/services/v2/service_types/{service_type_id}/plans"

    def fetch_page(next_url=None, params=None):
        return api_request(
            "GET",
            base_url,
            next_url or path,
            access_token,
            params=params,
            absolute_url=bool(next_url),
        )

    params = {"per_page": 100}
    try:
        payload = fetch_page(params=params)
        data = payload.get("data") or []
        links = payload.get("links") or {}
        next_url = links.get("next")
        while next_url:
            payload = fetch_page(next_url=next_url, params=None)
            data.extend(payload.get("data") or [])
            next_url = (payload.get("links") or {}).get("next")
    except PcoApiError as exc:
        if exc.status_code != 400:
            raise
        data = list_all_pages(lambda next_url: fetch_page(next_url=next_url))

    filtered = []
    for plan in data:
        attributes = plan.get("attributes") or {}
        sort_date = attributes.get("sort_date") or ""
        if sort_date and sort_date.startswith(service_date):
            filtered.append(
                {
                    "id": plan.get("id"),
                    "title": attributes.get("title") or "Untitled plan",
                    "sort_date": sort_date,
                }
            )
    return filtered


def list_plans_by_title(base_url, access_token, service_type_id, title):
    path = f"/services/v2/service_types/{service_type_id}/plans"
    rows = list_all_pages(
        lambda next_url: api_request(
            "GET",
            base_url,
            next_url or path,
            access_token,
            params=None if next_url else {"per_page": 100},
            absolute_url=bool(next_url),
        )
    )
    expected = (title or "").strip()
    return [
        row
        for row in rows
        if ((row.get("attributes") or {}).get("title") or "").strip() == expected
    ]


def list_plan_times(base_url, access_token, service_type_id, plan_id):
    path = f"/services/v2/service_types/{service_type_id}/plans/{plan_id}/plan_times"
    return list_all_pages(
        lambda next_url: api_request(
            "GET",
            base_url,
            next_url or path,
            access_token,
            absolute_url=bool(next_url),
        )
    )


def delete_plan_item(base_url, access_token, service_type_id, plan_id, item_id):
    path = (
        f"/services/v2/service_types/{service_type_id}/plans/{plan_id}/items/{item_id}"
    )
    api_request("DELETE", base_url, path, access_token)


def create_plan_item(base_url, access_token, service_type_id, plan_id, payload):
    path = f"/services/v2/service_types/{service_type_id}/plans/{plan_id}/items"
    return api_request("POST", base_url, path, access_token, json=payload)


def update_plan_item(
    base_url, access_token, service_type_id, plan_id, item_id, payload
):
    path = (
        f"/services/v2/service_types/{service_type_id}/plans/{plan_id}/items/{item_id}"
    )
    return api_request("PATCH", base_url, path, access_token, json=payload)


def fetch_plan(base_url, access_token, service_type_id, plan_id):
    path = f"/services/v2/service_types/{service_type_id}/plans/{plan_id}"
    return api_request("GET", base_url, path, access_token)


def create_plan(
    base_url, access_token, service_type_id, title, plan_date, series_title
):
    attributes = {"title": title}
    if series_title:
        attributes["series_title"] = series_title
    payload = {"data": {"type": "Plan", "attributes": attributes}}
    path = f"/services/v2/service_types/{service_type_id}/plans"
    return api_request("POST", base_url, path, access_token, json=payload)


def create_plan_time(
    base_url,
    access_token,
    service_type_id,
    plan_id,
    plan_date,
    plan_time,
    tz_offset_minutes,
):
    starts_at, ends_at = _build_plan_time_range(plan_date, plan_time, tz_offset_minutes)
    payload = {
        "data": {
            "type": "PlanTime",
            "attributes": {
                "time_type": "service",
                "starts_at": starts_at,
                "ends_at": ends_at,
            },
        }
    }
    path = f"/services/v2/service_types/{service_type_id}/plans/{plan_id}/plan_times"
    return api_request("POST", base_url, path, access_token, json=payload)


def import_plan_template(
    base_url, access_token, service_type_id, plan_id, plan_template_id
):
    if not plan_template_id:
        return None
    source_plan_id = str(plan_template_id)
    if source_plan_id.isdigit():
        source_plan_id = int(source_plan_id)
    payload = {
        "data": {
            "attributes": {
                "plan_id": source_plan_id,
                "copy_items": False,
                "copy_people": True,
                "copy_notes": True,
            }
        }
    }
    path = (
        f"/services/v2/service_types/{service_type_id}/plans/"
        f"{plan_id}/import_template"
    )
    return api_request("POST", base_url, path, access_token, json=payload)


def _build_plan_time_range(plan_date, plan_time, tz_offset_minutes):
    if not plan_date or not plan_time:
        raise PcoSyncError("Plan date and time are required.")
    if tz_offset_minutes is None:
        raise PcoSyncError("Timezone offset is required.")
    try:
        service_date = datetime.fromisoformat(plan_date).date()
    except ValueError as exc:
        raise PcoSyncError("Plan date must be in YYYY-MM-DD format.") from exc
    try:
        service_time = time.fromisoformat(plan_time)
    except ValueError as exc:
        raise PcoSyncError("Plan time must be in HH:MM format.") from exc
    try:
        offset_minutes = int(tz_offset_minutes)
    except (TypeError, ValueError) as exc:
        raise PcoSyncError("Timezone offset must be an integer.") from exc
    start_local = datetime.combine(service_date, service_time)
    start_dt = (start_local + timedelta(minutes=offset_minutes)).replace(
        tzinfo=timezone.utc
    )
    end_dt = start_dt + timedelta(hours=1)
    start_str = start_dt.isoformat(timespec="seconds").replace("+00:00", "Z")
    end_str = end_dt.isoformat(timespec="seconds").replace("+00:00", "Z")
    return start_str, end_str


def sync_service_plan(
    service_id,
    user_id,
    access_token,
    base_url,
    service_type_id,
    plan_id,
    sync_mode="delta",
    reviewed=None,
):
    _service, items = _load_service_plan(service_id, user_id)
    if not _service:
        raise PcoSyncError("Service not found.")
    payloads = build_pco_item_payloads(items)
    remote = None
    if reviewed:
        if (
            (reviewed["plan_id"] is not None and reviewed["plan_id"] != plan_id)
            or reviewed["type_id"] != service_type_id
            or reviewed["revision"] != _service["revision"]
            or reviewed["payloads"] != payloads
        ):
            raise PcoSyncError("The service changed. Review the plan again.")
        if reviewed["plan_id"] is not None:
            remote = reviewed["remote"]
    try:
        if sync_mode == "reset":
            if remote is None:
                raise PcoSyncError("Review the full replacement first.")
            _reset_pco_plan_items(
                service_id,
                base_url,
                access_token,
                service_type_id,
                plan_id,
                payloads,
                existing_items=remote,
            )
        elif sync_mode == "delta":
            _sync_pco_item_delta(
                service_id,
                base_url,
                access_token,
                service_type_id,
                plan_id,
                payloads,
                existing_items=remote,
                expected_links=reviewed["links"] if remote is not None else None,
            )
        else:
            raise PcoSyncError("Unknown publication action.")
    except PcoApiError as exc:
        raise PcoSyncError(str(exc)) from exc
    return {
        "synced_at": datetime.utcnow().isoformat(),
        "item_count": len(payloads),
    }


def _remote_hash(item):
    attrs = item.get("attributes") or {}
    return _pco_item_content_hash(
        {
            "title": attrs.get("title"),
            "html_details": _OPERATION_MARKER_RE.sub(
                "", attrs.get("html_details") or ""
            ),
        }
    )


def _item_order(items):
    return [
        str(item["id"])
        for item in sorted(
            items, key=lambda item: (item.get("attributes") or {}).get("sequence") or 0
        )
    ]


def publication_plan(service_id, remote, links, payloads, reset=False):
    """Compute one set of decisions for the signed review and execution.

    Represent new rows by their tokens until Planning Center assigns IDs.
    Only managed slots change order. Other items retain their relative order.
    """
    by_id = {str(i["id"]): i for i in remote}
    if len(by_id) != len(remote):
        raise PcoSyncError("Duplicate item in Planning Center. Review again.")
    # Older imports could associate an existing song, header or media item
    # with a text token. Never take over these Planning Center resources.
    protected = {
        k
        for k, item in by_id.items()
        if (item.get("attributes") or {}).get("item_type") not in (None, "item")
    }
    linked = {r["ordinarium_token"]: r for r in links}
    claimed = {str(r["pco_item_id"]) for r in links}
    if len(claimed) != len(links):
        raise PcoSyncError(
            "Several service elements refer to one Planning Center item."
        )
    groups = {
        "Add to plan": [],
        "Update in plan": [],
        "Keep in plan": [],
        "Remove from plan": [],
    }
    conflicts = []
    changes = []
    comparisons = []
    wanted = set()
    ids = {}
    removing = []

    def title(item):
        return _pco_item_title(item) or "Untitled item"

    for payload in payloads:
        token = payload["token"]
        if not token or token in wanted:
            raise PcoSyncError("Every published element needs a unique identifier.")
        wanted.add(token)
        link = linked.get(token)
        old_id = str(link["pco_item_id"]) if link else None
        key = (
            old_id
            if not reset and old_id in by_id and old_id not in protected
            else None
        )
        target = payload["payload"]["data"]
        if not key and not reset:
            marker = _pco_item_operation_marker(service_id, token)
            matches = [
                k
                for k, item in by_id.items()
                if k not in claimed
                and k not in protected
                and _remote_pco_item_marker(item) == marker
            ]
            if len(matches) > 1:
                raise PcoSyncError(
                    "Multiple items match. Review the plan in Planning Center."
                )
            if matches:
                key = matches[0]
                claimed.add(key)
        if not key:
            action = "Add to plan"
            if old_id in protected and not reset:
                conflicts.append(
                    f"“{title(by_id[old_id])}” is managed in Planning Center. It will stay in the plan alongside a new liturgy item."
                )
            elif link and not reset:
                conflicts.append(
                    f"{title(target)} was removed in Planning Center and will be recreated."
                )
        else:
            item = by_id[key]
            current = _remote_hash(item)
            previous = link["last_content_hash"] if link and key == old_id else None
            desired = payload["content_hash"]
            if current == desired:
                action = "Keep in plan"
            else:
                action = "Update in plan"
                comparisons.append(
                    {
                        "old": title(item),
                        "new": title(target),
                        "before": (item.get("attributes") or {}).get("html_details")
                        or "",
                        "after": target["attributes"].get("html_details") or "",
                    }
                )
                if current != previous:
                    conflicts.append(
                        f"“{title(item)}” changed in Planning Center. Publishing will overwrite its title and text."
                    )
        groups[action].append(title(target))
        changes.append((payload, key, action == "Update in plan"))
        if key:
            ids[token] = key

    removed_links = [r for r in links if r["ordinarium_token"] not in wanted]
    obsolete = {str(r["pco_item_id"]): r for r in removed_links}
    for key, item in by_id.items():
        if reset or (key in obsolete and key not in protected):
            removing.append(key)
            groups["Remove from plan"].append(title(item))
            if not reset and _remote_hash(item) != obsolete[key]["last_content_hash"]:
                conflicts.append(
                    f"“{title(item)}” was edited in Planning Center and will be removed."
                )
        elif key not in ids.values():
            groups["Keep in plan"].append(title(item))

    # The provider appends newly created items. Model that order first, then
    # substitute the desired liturgy into the managed positions only.
    tokens_by_id = {key: token for token, key in ids.items()}
    slots = [(tokens_by_id.get(k), k) for k in _item_order(remote) if k not in removing]
    slots.extend((p["token"], None) for p, k, _ in changes if not k)
    desired_tokens = [p["token"] for p, _, _ in changes]
    reorder = [token for token, _ in slots if token] != desired_tokens
    ordered = iter(desired_tokens)
    order = [(next(ordered), None) if token else (None, k) for token, k in slots]
    titles = {p["token"]: title(p["payload"]["data"]) for p, _, _ in changes}
    return {
        "changes": changes,
        "removing": removing,
        "removed_links": removed_links,
        "order": order,
        "review": {
            "groups": groups,
            "comparisons": comparisons,
            "conflicts": conflicts,
            "removing_items": bool(removing),
            "destructive": bool(conflicts or removing or reset),
            "order": (
                [titles[t] if t else title(by_id[k]) for t, k in order]
                if reorder
                else []
            ),
        },
    }


def _reorder_plan_items(
    base_url, access_token, service_type_id, plan_id, expected, ordered
):
    args = (base_url, access_token, service_type_id, plan_id)
    current = _item_order(list_plan_items(*args))
    if current == ordered:
        return
    if (
        current != expected
        or len(set(ordered)) != len(ordered)
        or set(current) != set(ordered)
    ):
        raise PcoSyncError("Plan order changed during publication. Review again.")
    path = f"/services/v2/service_types/{service_type_id}/plans/{plan_id}/item_reorder"
    api_request(
        "POST",
        base_url,
        path,
        access_token,
        json={"data": {"type": "PlanItemReorder", "attributes": {"sequence": ordered}}},
    )
    if _item_order(list_plan_items(*args)) != ordered:
        raise PcoSyncError(
            "Could not verify the published order. Review the plan again."
        )


def _sync_pco_item_delta(
    service_id,
    base_url,
    access_token,
    service_type_id,
    plan_id,
    payloads,
    existing_items=None,
    expected_links=None,
):
    db = get_gateway_connection()
    args = (base_url, access_token, service_type_id, plan_id)
    if existing_items is None:
        existing_items = list_plan_items(*args)
    links = list_service_pco_item_links(service_id, db=db)
    if expected_links is not None and links != expected_links:
        raise PcoSyncError("Item links changed. Review the plan again.")
    plan = publication_plan(service_id, existing_items, links, payloads)
    if plan["review"]["destructive"] and expected_links is None:
        raise PcoSyncError("Review changes in Planning Center before publishing.")
    expected = [k for k in _item_order(existing_items) if k not in plan["removing"]]
    ids = {}
    previous = {r["ordinarium_token"]: r for r in links}
    for payload, key, needs_update in plan["changes"]:
        token = payload["token"]
        if not key:
            created = create_plan_item(
                *args, _marked_pco_item_payload(service_id, payload)[0]
            )
            key = _extract_pco_item_id(created)
            if not key:
                raise PcoSyncError("Planning Center item creation failed.")
            expected.append(key)
        elif needs_update:
            update_plan_item(
                *args, key, _marked_pco_item_payload(service_id, payload)[0]
            )
        ids[token] = key
        old = previous.get(token)
        if (
            old
            and str(old["pco_item_id"]) == key
            and old["last_content_hash"] == payload["content_hash"]
            and old["last_position"] == payload["position"]
        ):
            continue
        upsert_service_pco_item_link(
            service_id,
            token,
            key,
            last_content_hash=payload["content_hash"],
            last_position=payload["position"],
            db=db,
        )

    for row in plan["removed_links"]:
        key = str(row["pco_item_id"])
        if key in plan["removing"]:
            delete_plan_item(*args, key)
        delete_service_pco_item_link(service_id, row["ordinarium_token"], db=db)
    if plan["review"]["order"]:
        ordered = [ids[token] if token else key for token, key in plan["order"]]
        _reorder_plan_items(*args, expected, ordered)


def _reset_pco_plan_items(
    service_id,
    base_url,
    access_token,
    service_type_id,
    plan_id,
    payloads,
    existing_items=None,
):
    db = get_gateway_connection()
    if existing_items is None:
        existing_items = list_plan_items(
            base_url, access_token, service_type_id, plan_id
        )
    for item in existing_items:
        item_id = _extract_pco_item_id({"data": item})
        if item_id:
            delete_plan_item(base_url, access_token, service_type_id, plan_id, item_id)
    clear_service_pco_item_links(service_id, db=db)
    for payload in payloads:
        token = payload.get("token")
        if not token:
            continue
        created = create_plan_item(
            base_url,
            access_token,
            service_type_id,
            plan_id,
            _marked_pco_item_payload(service_id, payload)[0],
        )
        created_id = _extract_pco_item_id(created)
        if not created_id:
            raise PcoSyncError("PCO item creation failed.")
        upsert_service_pco_item_link(
            service_id,
            token,
            created_id,
            last_content_hash=payload["content_hash"],
            last_position=payload["position"],
            db=db,
        )


def _pco_item_title(item):
    return ((item.get("attributes") or {}).get("title") or "").strip()


def _extract_pco_item_id(payload):
    data = payload.get("data") if payload else None
    if not data:
        return None
    item_id = data.get("id")
    if item_id is None:
        return None
    return str(item_id)
