"""Publish a reviewed edition without changing a service or restoring a version."""

from datetime import datetime, timezone
import json
import uuid
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from flask import abort, flash, g, redirect, render_template, request, url_for
from .auth_session import login_required
from .document_editions import audiences_for, requested
from .documents import layout_for, _parse, BASE
from .db import get_database_gateway
from .editions import frozen_payload, owner_fixed_edition, resolve_edition
from .error_pages import render_error
from .infrastructure import DatabaseStatement as SQL
from .service_formatting import full_date
from .service_review import digest, review_url
from .service_share_store import get_or_create_service_share
from .share_access import active_share, challenge


def timestamp(value, zone=None):
    moment = datetime.fromisoformat(value).replace(tzinfo=timezone.utc)
    if zone:
        try:
            moment = moment.astimezone(ZoneInfo(zone))
        except (ValueError, ZoneInfoNotFoundError):
            pass
    return f"{full_date(moment.date())} at {moment:%-I:%M %p %Z}"


def links_for(service_id, owner):
    return get_database_gateway().fetch_all(
        """
        select l.id,l.share_uuid,l.created_at,l.edition_id,l.label,l.expires_at,
        coalesce(json_extract(e.payload,'$.audience'),'celebrant') as audience,
        l.generation,l.password_hash is not null as protected,
        coalesce(l.expires_at<=CURRENT_TIMESTAMP,0) as expired from service_links l
        join services s on l.service_id=s.id
        left join service_editions e on e.id=l.edition_id and e.service_id=s.id
        where s.id=? and s.user_id=? and l.revoked_at is null
        union all
        select 'legacy',l.share_uuid,l.created_at,null,'',null,'celebrant',0,0,0 from service_shares l
        join services s on l.service_id=s.id
        where s.id=? and s.user_id=?
        order by created_at desc""",
        (service_id, owner, service_id, owner),
    )


def publish(service_id, owner, edition, request_id):
    # The client nonce only deduplicates retries. Neither the content nor the
    # public capability is supplied by the client.
    db = get_database_gateway()
    edition_id = uuid.uuid4().hex
    link_id = uuid.uuid4().hex
    db.batch(
        [
            SQL(
                """insert into service_editions(id,service_id,payload)
            select ?,s.id,? from services s where s.id=? and s.user_id=? and s.revision=?
            and not exists (select 1 from service_links where service_id=s.id and request_id=?)""",
                (
                    edition_id,
                    json.dumps(frozen_payload(edition), ensure_ascii=False),
                    service_id,
                    owner,
                    edition["revision"],
                    request_id,
                ),
            ),
            SQL(
                """insert into service_links(id,service_id,edition_id,share_uuid,label,request_id)
            select ?,service_id,id,?,?,? from service_editions where id=?""",
                (
                    link_id,
                    str(uuid.uuid4()),
                    edition["label"],
                    request_id,
                    edition_id,
                ),
            ),
        ]
    )
    return db.fetch_one(
        """select id from service_links where service_id=? and request_id=? and revoked_at is null""",
        (service_id, request_id),
    )


def register_publication(bp):
    bp.add_app_template_global(timestamp, "publication_time")

    @bp.route("/service/<int:service_id>/publish", methods=["GET", "POST"])
    @login_required
    def publish_service(service_id):
        owner = g.user["id"]
        values = request.form if request.method == "POST" else request.args
        version = values.get("version") or None
        audience, selected = requested(values)
        layout = layout_for(get_database_gateway(), owner, service_id)
        if request.method == "POST" and values.get("layout_override"):
            try:
                layout = _parse({**BASE, **layout}, export=True)
            except ValueError:
                abort(400)
        edition = resolve_edition(
            service_id,
            owner,
            version=version,
            audience=audience,
            selected=selected,
            layout=layout,
        )
        if not edition:
            abort(404)
        db = get_database_gateway()
        message = None
        if request.method == "POST" and values.get("action") != "preview":
            action = values.get("action")
            if action == "live":
                if version or audience != "celebrant":
                    abort(400)
                if edition["pending"]:
                    return redirect(review_url(service_id, "share"))
                link = get_or_create_service_share(service_id, owner)
                if not link:
                    abort(404)
                if link.get("expired"):
                    return redirect(url_for("main.manage_links", service_id=service_id))
                return redirect(
                    url_for(
                        "main.publish_service", service_id=service_id, _anchor="links"
                    )
                )
            if action != "publish":
                abort(400)
            required = {item["fingerprint"] for item in edition["pending"]}
            if values.get("stamp") != edition["stamp"]:
                message = "The service changed. Check this refreshed preview before publishing."
            elif (
                edition.get("included_names") and values.get("names_reviewed") != "yes"
            ):
                message = "Review the participant names before publishing."
            elif edition["blocked"] or not required.issubset(
                values.getlist("accepted")
            ):
                message = (
                    "Correct the service or confirm each choice before publishing."
                )
            else:
                try:
                    nonce = uuid.UUID(values.get("request_id", "")).hex
                except ValueError:
                    abort(400)
                link = publish(service_id, owner, edition, nonce)
                if link:
                    flash("Fixed version published.", "success")
                    return redirect(
                        url_for(
                            "main.publish_service",
                            service_id=service_id,
                            _anchor="link-" + link["id"],
                        )
                    )
                message = "The service changed. Reload before publishing."
        versions = db.fetch_all(
            """select id,label,created_at from service_history where service_id=? and user_id=? and kind='named' order by id desc""",
            (service_id, owner),
        )
        links = links_for(service_id, owner)
        return render_template(
            "publication.html",
            service_id=service_id,
            edition=edition,
            audiences=audiences_for(edition["context"].get("rite")),
            versions=versions,
            version=version,
            links=links,
            request_id=uuid.uuid4().hex,
            message=message,
        ), (409 if message else 200)

    @bp.after_request
    def private_publication(response):
        if request.endpoint in {
            "main.publish_service",
            "main.shared_text",
            "main.manage_links",
            "main.share_qr",
            "main.service_share",
        }:
            response.headers.update(
                {
                    "Cache-Control": "private, no-store",
                    "X-Robots-Tag": "noindex, nofollow, noarchive",
                    "Referrer-Policy": "no-referrer",
                }
            )
        return response


def live_update(db, row, edition):
    # Changes outside the service, e.g. a new house text, need a new timestamp.
    fingerprint = digest(edition["context"])
    previous = db.fetch_one(
        "select digest,updated_at from service_live_updates where service_id=?",
        (row["service_id"],),
    )
    if previous and previous["digest"] == fingerprint:
        return previous["updated_at"]
    updated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    db.execute(
        """insert into service_live_updates(service_id,digest,updated_at)
        select id,?,? from services where id=? and revision=?
        on conflict(service_id) do update set digest=excluded.digest,updated_at=excluded.updated_at
        where service_live_updates.digest!=excluded.digest""",
        (fingerprint, updated, row["service_id"], edition["revision"]),
    )
    return updated


def display_share(share_uuid):
    db = get_database_gateway()
    row = active_share(share_uuid)
    if not row:
        return render_error("Share link not found.", 404)
    denied = challenge(row, share_uuid)
    if denied is not None:
        return denied
    sid = row["service_id"]
    if row["edition_id"]:
        edition = owner_fixed_edition(sid, row["user_id"], row["edition_id"], "share")
        if not edition:
            return render_error("This edition is unavailable.", 409)
        label = (
            "Continuing link · approved version"
            if row["advancing_audience"]
            else "Fixed version"
        )
        updated = edition["created_at"]
    else:
        edition = resolve_edition(sid, row["user_id"])
        if (
            not edition
            or edition["blocked"]
            or any(item.get("fallback") for item in edition["pending"])
        ):
            return render_error(
                "This service is being updated. Please try again later.", 409
            )
        label = "Live · follows edits"
        updated = live_update(db, row, edition)
    audiences = audiences_for(edition["context"].get("rite"))
    return render_template(
        "text.html",
        service_id=sid,
        allow_export=False,
        live_change=not row["edition_id"],
        publication=label
        + " · "
        + audiences.get(edition["audience"], audiences["celebrant"]),
        generated_at_display=timestamp(updated, edition.get("zone")),
        **edition["context"],
    )
