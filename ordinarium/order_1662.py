"""Preview and atomically apply the AST Additional Directions, pp. 142–143."""

from datetime import date
import json

from flask import abort, jsonify, request

from .auth_session import login_required
from .db import get_database_gateway
from .infrastructure import DatabaseStatement
from .liturgical_dates import resolve_season
from .liturgical_observances import resolve_observance
from .placements import EXHORTATION, OPENING, placement_options
from .plan_access import plan_owner
from .plan_items import build_plan_items
from .plan_tokens import parse_plan_tokens
from .planning_time import read_metadata
from .service_review import digest
from .service_rubric_hints import resolve_service_rubric_hints
from .text_overrides import load_user_text_overrides
from .service_store import load_service_payload, update_service_columns

from .order_1662_rules import (
    AST,
    DEFAULT,
    EXCLUDED,
    FORMS,
    HISTORIC,
    PENITENTIAL,
    recover,
    remember,
)

LABELS = {
    OPENING: "The Lord’s Prayer · Opening",
    EXHORTATION: "The Exhortation",
    "text:1269": "First lesson",
    "text:1270": "Psalm",
    "text:1271": "Second lesson",
    "text:1272": "Gospel",
    "text:1283": "The Lord’s Prayer",
}


def _with_custom(order, current, hidden):
    # Keep custom elements with the nearest preceding retained section.
    after = {None: []}
    anchor = None
    for token in current:
        if token in order and token not in hidden:
            anchor = token
        elif token.startswith("custom:"):
            after.setdefault(anchor, []).append(token)
    result = after[None]
    for token in order:
        result.extend((token, *after.get(token, [])))
    return result


def _proposal(sid, saved, preset, ending):
    old = parse_plan_tokens(saved["text_order"])
    hidden = set(parse_plan_tokens(saved["text_disabled"]))
    overrides = load_user_text_overrides(saved["user_id"])
    items = build_plan_items(
        sid, AST, old, hidden, user_id=saved["user_id"], overrides_by_text_id=overrides
    )
    current = {r["token"]: r for r in items}
    options = dict(saved["service_option_values"])
    restore = read_metadata(saved["planning_metadata"]).get("before1662")
    notes, blockers = [], []
    historic = preset == "1662"
    if historic:
        stock = HISTORIC + EXCLUDED
        if EXHORTATION not in old:
            restore = remember(hidden, options)
            hidden.difference_update(HISTORIC)
            season = resolve_season(date.fromisoformat(saved["service_date"]))
            if season in {
                "Lent",
                "Holy Week",
                "Advent",
            } or "text:1267" in parse_plan_tokens(saved["text_disabled"]):
                restore["seasonal_gloria"] = "text:1267" not in restore["hidden"]
                hidden.add("text:1267")
        hidden.update(EXCLUDED)
        if ending == "remainder":
            options["order1662.ending"] = ending
        else:
            options.pop("order1662.ending", None)
        options.update(FORMS)
        notes.append(
            "The Decalogue and Nicene Creed are selected. Communion follows the words over the cup."
        )
        observance = resolve_observance(
            date.fromisoformat(saved["service_date"]), saved["observance_handle"]
        )
        handle = saved["observance_handle"] or (
            observance.handle if observance else None
        )
        notes.extend(resolve_service_rubric_hints(handle)[:1])
        if "text:1267" in hidden:
            notes.append("The Gloria is left out. You can include it in Plan.")
        alternate = set()
        if options.get("prayers.form") == "rat" and 81 in overrides:
            alternate.add("text:1275")
        if (
            ending == "standard"
            and options.get("post_communion.form") == "other_rite"
            and 94 in overrides
        ):
            alternate.add("text:1288")
        for token in (
            "text:1264",
            "text:1274",
            "text:1275",
            "text:1282",
            "text:1283",
            "text:1288",
        ):
            row = current[token]
            if token in alternate or row["house_use_applied"]:
                blockers.append(
                    f"Review the local wording for {row['title']} before switching orders. Restore the prayer book text to continue."
                )
    else:
        stock = (
            DEFAULT
            if preset == "default"
            else PENITENTIAL + tuple(t for t in DEFAULT if t not in PENITENTIAL)
        )
        recover(hidden, options, restore)
        restore = None
        notes.append(
            "The opening prayer and separate Exhortation are removed. The Prayer of Consecration returns to one section."
        )
    order = _with_custom(stock, current, hidden)
    options = placement_options(order, options)
    disabled = [t for t in order if t in hidden]
    if any(t.startswith("custom:") for t in current):
        notes.append("Check the position of your custom sections below.")
    if saved["user_id"] < 0:
        notes.append(
            "Music and team notes stay with their sections. Check any sections left out."
        )
    previous = {t: i for i, t in enumerate(current)}
    rows = []
    for index, token in enumerate(order):
        row = current.get(token, {})
        title = row.get("placement_label") or row.get("title")
        if not token.startswith("custom:"):
            title = LABELS.get(token, title)
        if token == "text:1274":
            title = {
                "apostles": "The Apostles’ Creed",
                "athanasian": "The Athanasian Creed",
            }.get(options.get("creed.form"), title)
        if token == "text:1264" and options.get("law.form") == "decalogue":
            title = "The Decalogue"
        if token == "text:1288" and options.get("order1662.ending") == "remainder":
            title = "Post Communion Prayer · Conclusion of the Prayer of Consecration"
        change = ""
        if token not in previous:
            change = "Added"
        elif row["disabled"] != (token in hidden):
            change = "Left out" if token in hidden else "Included"
        elif previous[token] != index and token not in hidden:
            change = "Moved"
        if historic and token == "text:1282":
            change = "Ends at distribution"
        rows.append(dict(title=title, change=change, disabled=token in hidden))
    updated = dict(
        saved, text_order=order, text_disabled=disabled, service_option_values=options
    )
    changed = (
        old != order
        or set(disabled) != set(parse_plan_tokens(saved["text_disabled"]))
        or options != saved["service_option_values"]
    )
    result = dict(
        ok=True,
        preset=preset,
        ending=ending,
        rows=rows,
        notes=notes,
        blockers=blockers,
        changed=changed,
    )
    result["stamp"] = digest([sid, saved["revision"], order, options, restore, result])
    return result, updated, restore


def register_order_routes(bp):
    @bp.post("/service/<int:service_id>/order-preview", defaults={"apply": False})
    @bp.post("/service/<int:service_id>/order-apply", defaults={"apply": True})
    @login_required
    def order_review(service_id, apply):
        db = get_database_gateway()
        saved = load_service_payload(db, service_id, plan_owner(service_id))
        if (
            not saved
            or saved["rite"] != AST
            or saved["service_option_values"].get("special.rite")
        ):
            abort(404)
        data = request.get_json(silent=True)
        if not isinstance(data, dict) or not saved["service_date"]:
            return jsonify(ok=False, error="Choose a service date first."), 400
        stale = (
            jsonify(
                ok=False,
                error="The plan changed. Reload it and review the order again.",
            ),
            409,
        )
        if data.get("revision") != saved["revision"]:
            return stale
        preset = data.get("preset")
        ending = data.get(
            "ending", saved["service_option_values"].get("order1662.ending", "standard")
        )
        if preset not in ("1662", "default", "penitential") or ending not in (
            "standard",
            "remainder",
        ):
            return jsonify(ok=False, error="Choose an available order and prayer."), 400
        if preset != "1662" and EXHORTATION not in parse_plan_tokens(
            saved["text_order"]
        ):
            return stale
        result, updated, restore = _proposal(service_id, saved, preset, ending)
        if not apply:
            return jsonify(result)
        if result["stamp"] != data.get("stamp") or result["blockers"]:
            return stale
        if result["changed"]:
            metadata = DatabaseStatement(
                """update services set planning_metadata=json_patch(coalesce(planning_metadata,'{}'),?)
                where id=? and user_id=?""",
                (json.dumps({"before1662": restore}), service_id, saved["user_id"]),
            )
            update_service_columns(db, service_id, updated, [metadata])
        return jsonify(ok=True)
