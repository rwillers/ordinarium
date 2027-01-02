"""Evaluate the saved service again at each output boundary."""

from datetime import date
from hashlib import sha256
import json

from flask import g, request, redirect, render_template, url_for, flash, abort

from .plan_access import plan_owner, editor_batch
from .infrastructure import DatabaseStatement as SQL
from .auth_session import login_required
from .db import get_database_gateway
from .planning_time import read_metadata
from .review_findings import findings
from .review_exceptions import exceptions
from .service_store import load_service_for_text
from .text_rendering import build_rendered_ordinaries

DESTINATIONS = {
    "owner": "Service",
    "share": "Shared link",
    "pdf": "PDF",
    "word": "Word",
    "pco": "Planning Center",
}


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()


def check_service(service_id, owner, destination, saved=None, *, resolved_rows=None):
    service, data = saved or load_service_for_text(service_id, owner)
    if not service or service["user_id"] != owner:
        return None
    service = dict(service)
    rows = (
        resolved_rows
        if resolved_rows is not None
        else (
            build_rendered_ordinaries(
                service_id,
                service,
                data,
                user_id=owner,
                reading_destination=destination,
                stable_choices=True,
                link_lesson_references=False,
            )
            or []
        )
    )
    issues = findings(service, data, rows, destination)
    issues.extend(exceptions(service_id, owner, service, data, rows))
    accepted = (
        read_metadata(service["planning_metadata"]).get("accepted_findings") or []
    )
    for item in issues:
        key = item["key"]
        if "fingerprint" not in item:
            item["fingerprint"] = digest(
                [
                    service_id,
                    service["service_date"],
                    item["message"],
                    destination if item.get("fallback") else None,
                    key,
                    data["lesson_overrides"].get("_readings", {}).get(key),
                    [r for r in rows if r["token"] == key],
                ]
            )
        item["accepted"] = item["kind"] == "warning" and item["fingerprint"] in accepted
    pending = [i for i in issues if i["kind"] != "info" and not i["accepted"]]
    # A reference decision is specific to its destination. Keep confirmations
    # for other destinations only while the corresponding choice still exists.
    other_fallbacks = set()
    for issue in issues:
        if not issue.get("fallback"):
            continue
        key = issue["key"]
        for other in {"owner", "share"} - {destination}:
            other_fallbacks.add(
                digest(
                    [
                        service_id,
                        service["service_date"],
                        issue["message"],
                        other,
                        key,
                        data["lesson_overrides"].get("_readings", {}).get(key),
                        [],
                    ]
                )
            )
    stamp = digest(
        [service_id, owner, destination, service["revision"], data, rows, issues]
    )
    return dict(
        issues=issues,
        preserved=other_fallbacks.intersection(accepted),
        pending=pending,
        blocked=any(i["kind"] == "block" for i in pending),
        stamp=stamp,
        revision=service["revision"],
        service=service,
        data=data,
        destination=destination,
    )


def needs_review(service_id, owner, destination, saved=None):
    result = check_service(service_id, owner, destination, saved)
    return bool(result and result["pending"])


def review_url(service_id, destination):
    return url_for(
        "main.review_service", service_id=service_id, destination=destination
    )


def register_review(bp):
    @bp.route("/service/<int:service_id>/review", methods=["GET", "POST"])
    @login_required
    def review_service(service_id):
        destination = request.args.get("destination", "owner")
        if destination not in DESTINATIONS:
            abort(404)
        review = check_service(service_id, plan_owner(service_id), destination)
        if not review:
            abort(404)
        if request.method == "POST":
            if request.form.get("stamp") != review["stamp"]:
                flash(
                    "The service changed. Check the latest version before continuing.",
                    "error",
                )
                return redirect(review_url(service_id, destination))
            allowed = {
                item["fingerprint"]
                for item in review["issues"]
                if item["kind"] == "warning"
            }
            selected = sorted(set(request.form.getlist("accepted")) & allowed)
            download = destination in {"word", "pdf"} and any(
                i.get("fallback") for i in review["issues"]
            )
            one_time = {
                i["fingerprint"]
                for i in review["issues"]
                if i.get("fallback") and download
            }
            if download and (review["blocked"] or not allowed.issubset(selected)):
                flash(
                    "Resolve each finding or confirm the reference before downloading.",
                    "error",
                )
                return redirect(review_url(service_id, destination))
            statement = SQL(
                """update services set planning_metadata=json_set(coalesce(planning_metadata,'{}'),'$.accepted_findings',json(?))
                where id=? and user_id=? and revision=? and planning_metadata is ?""",
                (
                    json.dumps(
                        sorted((set(selected) - one_time) | review["preserved"])
                    ),
                    service_id,
                    plan_owner(service_id),
                    review["revision"],
                    review["service"]["planning_metadata"],
                ),
            )
            update = editor_batch(
                get_database_gateway(), [statement], plan_owner(service_id)
            )[-1].metadata
            if not update.changes:
                flash("The service changed. Check the latest version.", "error")
            elif download:
                from .text_routes import _export_service

                return _export_service(
                    "docx" if destination == "word" else "pdf",
                    service_id,
                    review["service"],
                    review["data"],
                    plan_owner(service_id),
                    reviewed=True,
                )
            else:
                flash("Review saved.", "success")
            return redirect(review_url(service_id, destination))
        day = review["service"]["service_date"]
        display_date = (
            date.fromisoformat(day).strftime("%A, %B %-d, %Y")
            if day
            else "No date selected"
        )
        return (
            render_template(
                "service_review.html",
                service_id=service_id,
                display_date=display_date,
                destination_name=DESTINATIONS[destination],
                **review
            ),
            200,
            {"Cache-Control": "private, no-store"},
        )
