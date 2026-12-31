"""Read-only comparisons for the service editor and queued batch sync."""

import hashlib
import json

from flask import current_app
from itsdangerous import BadSignature, URLSafeTimedSerializer

from . import pco_sync as sync
from .pco_store import get_service_pco_link, list_service_pco_item_links

ACTIONS = {
    "sync_linked": "Sync changes",
    "reset_linked": "Replace plan contents",
    "adopt_linked": "Import additional items",
    "link_existing": "Link and import additional items",
    "reset_existing": "Link and replace plan contents",
    "create_new": "Create plan and sync",
    "skip": "Skip",
}


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _signer():
    return URLSafeTimedSerializer(
        current_app.secret_key, salt="planning-center-review-v1"
    )


def receipt(owner, request_data, previews):
    return _signer().dumps(
        [
            owner,
            digest(request_data),
            [p["revision"] for p in previews],
            any(p["destructive"] for p in previews),
        ]
    )


def read_receipt(token, owner, request_data, confirmed):
    if not isinstance(token, str):
        return None
    try:
        user, request_hash, revisions, destructive = _signer().loads(token, max_age=900)
    except BadSignature:
        return None
    if (
        owner != user
        or request_hash != digest(request_data)
        or (destructive and not confirmed)
    ):
        return None
    return revisions


def preview_row(db, owner, row, base_url, access_token, reviewed=None):
    mode = row["mode"]
    if mode not in ACTIONS:
        raise sync.PcoSyncError("Invalid sync action.")
    service_id = int(row["service_id"])
    service, items = sync._load_service_plan(service_id, owner)
    if not service:
        raise sync.PcoSyncError("Service not found.")
    link = dict(get_service_pco_link(service_id, db=db) or {})
    if mode.endswith("_linked"):
        type_id, plan_id = link.get("pco_service_type_id"), link.get("pco_plan_id")
    else:
        type_id, plan_id = row.get("pco_service_type_id"), row.get("pco_plan_id")
    if mode == "create_new":
        plan_id = None
    if not type_id or (not plan_id and mode != "create_new"):
        raise sync.PcoSyncError("Choose a service type and plan.")
    same_plan = bool(
        plan_id
        and plan_id == link.get("pco_plan_id")
        and type_id == link.get("pco_service_type_id")
    )
    remote = (
        sync.list_plan_items(base_url, access_token, type_id, plan_id)
        if plan_id
        else []
    )
    links = list_service_pco_item_links(service_id, db=db) if same_plan else []
    payloads = sync.build_pco_item_payloads(items)
    if reviewed is not None and plan_id:
        reviewed.update(
            plan_id=plan_id,
            type_id=type_id,
            revision=service["revision"],
            remote=remote,
            links=links,
            payloads=payloads,
        )
    result = compare(service_id, mode, remote, links, payloads)
    result.update(
        action=ACTIONS[mode],
        date=service["service_date"],
        plan=(link.get("pco_plan_title") if same_plan else None)
        or (f"Plan {plan_id}" if plan_id else "New plan"),
        service_type=(
            link.get("pco_service_type_name")
            if same_plan
            else row.get("pco_service_type_name")
        )
        or type_id,
        template=row.get("pco_plan_template_id") if mode == "create_new" else None,
        switches=bool(link and not same_plan),
        revision=digest(
            [
                service_id,
                service["service_date"],
                service["revision"],
                mode,
                type_id,
                plan_id,
                link.get("pco_plan_id"),
                payloads,
                links,
                [[i.get("id"), i.get("attributes")] for i in remote],
            ]
        ),
    )
    return result


def compare(service_id, mode, remote, links, payloads):
    """Follow the same matching, marker reconciliation and rebuild rules as sync."""
    by_id = {str(i["id"]): i for i in remote}
    by_token = {r["ordinarium_token"]: r for r in links}
    linked_ids = {str(r["pco_item_id"]) for r in links}
    reset = mode in ("reset_linked", "reset_existing")
    adopt = mode in ("adopt_linked", "link_existing")
    rebuild = mode == "sync_linked" and sync._requires_order_rebuild(
        payloads, by_token, set(by_id)
    )
    groups = {
        "Add to plan": [],
        "Update in plan": [],
        "Keep in plan": [],
        "Import into Ordinarium": [],
        "Remove from plan": [],
    }

    def title(item):
        return sync._pco_item_title(item) or "Untitled item"

    if adopt:
        matches = sync._match_pco_items_to_payloads(remote, payloads)
        matched = {
            r["ordinarium_token"]
            for r in links
            if str(r["pco_item_id"]) in by_id and str(r["pco_item_id"]) not in matches
        }
        matched.update(p["token"] for p in matches.values())
        for item_id, item in by_id.items():
            if item_id not in matches and item_id not in linked_ids:
                groups["Import into Ordinarium"].append(title(item))
            else:
                groups["Keep in plan"].append(title(item))
        for p in payloads:
            if p["token"] not in matched:
                groups["Add to plan"].append(title(p["payload"]["data"]))
    else:
        handled = set()
        for p in payloads:
            token = p["token"]
            link = by_token.get(token)
            item_id = str(link["pco_item_id"]) if link else None
            action = "Add to plan"
            if not reset and not rebuild:
                if item_id in by_id:
                    handled.add(item_id)
                    action = (
                        "Keep in plan"
                        if link["last_content_hash"] == p["content_hash"]
                        else "Update in plan"
                    )
                else:
                    marker = sync._pco_item_operation_marker(service_id, token)
                    candidates = [
                        key
                        for key, item in by_id.items()
                        if key not in linked_ids
                        and sync._remote_pco_item_marker(item) == marker
                    ]
                    if len(candidates) > 1:
                        raise sync.PcoSyncError(
                            "Multiple items match. Review the plan in Planning Center."
                        )
                    if candidates:
                        handled.add(candidates[0])
                        action = "Keep in plan"
            groups[action].append(
                title(by_id[item_id])
                if action == "Keep in plan" and item_id in by_id
                else title(p["payload"]["data"])
            )
        for key, item in by_id.items():
            if key not in handled:
                action = (
                    "Remove from plan" if reset or key in linked_ids else "Keep in plan"
                )
                groups[action].append(title(item))
    return {
        "groups": groups,
        "rebuild": rebuild,
        "destructive": reset or bool(groups["Remove from plan"]),
        "adopt": adopt,
    }
