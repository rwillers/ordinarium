"""Read-only comparisons for the service editor and queued batch sync."""

import hashlib
import json

from flask import current_app
from itsdangerous import BadSignature, URLSafeTimedSerializer

from . import pco_sync as sync
from .pco_schedule import creation_schedule
from .pco_store import (
    get_service_pco_link,
    list_service_pco_item_links,
    plan_setup_generation,
)

ACTIONS = {
    "sync_linked": "Publish changes",
    "reset_linked": "Replace entire plan contents",
    "link_existing": "Link and publish",
    "create_new": "Create plan and publish",
}


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _signer():
    return URLSafeTimedSerializer(
        current_app.secret_key, salt="planning-center-publish-v2"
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
        raise sync.PcoSyncError("Invalid publication action.")
    service_id = int(row["service_id"])
    service, items = sync._load_service_plan(service_id, owner)
    if not service:
        raise sync.PcoSyncError("Service not found.")
    link = dict(get_service_pco_link(service_id, db=db) or {})
    if mode.endswith("_linked"):
        type_id, plan_id = link.get("pco_service_type_id"), link.get("pco_plan_id")
    else:
        type_id, plan_id = row.get("pco_service_type_id"), row.get("pco_plan_id")
    schedule = row.get("pco_schedule") if mode == "create_new" else None
    if mode == "create_new":
        if schedule:
            try:
                latest = creation_schedule(
                    service,
                    {
                        "pco_plan_time": schedule["time"],
                        "pco_plan_zone": schedule["zone"],
                        "pco_plan_tz_offset": schedule["offset"],
                        "pco_plan_fold": schedule.get("fold"),
                    },
                )
            except ValueError as exc:
                raise sync.PcoSyncError(str(exc)) from exc
            if latest != schedule:
                raise sync.PcoSyncError(
                    "The service schedule changed. Review it again."
                )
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
    if reviewed is not None:
        reviewed.update(
            plan_id=plan_id,
            type_id=type_id,
            revision=service["revision"],
            remote=remote,
            links=links,
            payloads=payloads,
        )
    result = sync.publication_plan(
        service_id, remote, links, payloads, reset=mode == "reset_linked"
    )["review"]
    result.update(
        action=ACTIONS[mode],
        schedule=schedule,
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
                (
                    [
                        "publish-v2",
                        plan_setup_generation(service_id, db=db),
                        schedule,
                        row.get("pco_plan_template_id") or "",
                    ]
                    if mode == "create_new"
                    else "publish-v2"
                ),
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
