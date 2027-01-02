"""Owner-scoped print defaults and per-download choices."""

import base64
import io
import json
from datetime import date

from flask import abort, flash, g, redirect, render_template, request, url_for

from .plan_access import plan_owner
from .auth_session import login_required
from .db import get_database_gateway
from .planning_defaults import ACTIVE_OWNER, active_parish
from .planning_time import read_metadata
from .service_review import review_url
from .document_editions import audiences_for, requested
from .editions import resolve_edition, owner_fixed_edition
from .service_store import load_service_for_text
from .text_export import format_document, render_text_export_html

OPTIONS = {
    "paper": ("Paper size", {"letter": "US Letter", "a4": "A4"}),
    "size": ("Text size", {str(n): f"{n} pt" for n in (11, 12, 14, 16, 18)}),
    "font": (
        "Typeface",
        {"Georgia": "Georgia", "Arial": "Arial", "Times New Roman": "Times New Roman"},
    ),
    "breaks": (
        "Page breaks",
        {"auto": "Flow continuously", "sections": "Start each section on a new page"},
    ),
    "numbers": ("Page numbers", {"off": "Hide", "on": "Show"}),
}
LABELS = {
    "name": "Parish name",
    "header": "Repeated header",
    "footer": "Repeated footer",
}
BASE = {k: next(iter(v)) for k, (_, v) in OPTIONS.items()}


def _stored(db, owner, key):
    row = db.fetch_one(
        "select data from planning_library where user_id=? and kind='documents' and key=?",
        (owner, key),
    )
    return read_metadata(row["data"] if row else None)


def _layers(db, owner, template_id=None):
    parish = active_parish(db, owner)
    if parish:
        yield _stored(db, parish["owner_id"], "parish:" + parish["id"])
    yield _stored(db, owner, "personal")
    if template_id:
        yield _stored(db, owner, "template:" + template_id)


def layout_for(db, owner, service_id):
    service = db.fetch_one(
        "select planning_metadata from services where id=? and user_id=?",
        (service_id, owner),
    )
    if not service:
        return {}
    if owner < 0:
        parish = db.fetch_one(
            """select p.owner_id,p.id from workspace_resources w
            join parishes p on p.id=w.parish_id where w.resource_id=?""",
            (owner,),
        )
        return (
            _stored(db, parish["owner_id"], "parish:" + parish["id"]) if parish else {}
        )
    template_id = read_metadata(service["planning_metadata"]).get("template_id")
    layout = {}
    for values in _layers(db, owner, template_id):
        layout.update(values)
    return {**BASE, **layout} if layout else {}


def _logo(upload):
    from PIL import Image, ImageOps

    data = upload.stream.read(1048577)
    try:
        if len(data) > 1048576:
            raise ValueError
        with Image.open(io.BytesIO(data), formats=["PNG", "JPEG"]) as image:
            if image.width * image.height > 4000000:
                raise ValueError
            image.thumbnail((240, 160))
            image = ImageOps.exif_transpose(image).convert("RGBA")
            image.info.clear()
            buffer = io.BytesIO()
            image.save(buffer, format="PNG")
            return base64.b64encode(buffer.getvalue()).decode("ascii")
    except (Image.DecompressionBombError, OSError, ValueError, SyntaxError) as exc:
        raise ValueError(
            "Choose a PNG or JPEG up to 1 MB and four megapixels."
        ) from exc


def _parse(current, *, export=False):
    values = {}
    for key, (label, choices) in OPTIONS.items():
        value = request.form.get(key, current.get(key, ""))
        if value and value not in choices:
            raise ValueError("Check the choice for " + label.lower() + ".")
        if value:
            values[key] = value
    for key, label in LABELS.items():
        value = request.form.get(key, current.get(key, "")).strip()
        if len(value) > 50 or any(not c.isprintable() for c in value):
            raise ValueError(f"{label} must fit on one line of up to 50 characters.")
        if value:
            values[key] = value
    if current.get("logo") and not request.form.get("remove_logo"):
        values["logo"] = current["logo"]
    if not export and request.files.get("logo"):
        values["logo"] = _logo(request.files["logo"])
    return values


def register_documents(bp):
    @bp.route("/settings/documents", methods=["GET", "POST"])
    @login_required
    def document_defaults():
        db = get_database_gateway()
        owner = g.user["id"]
        key = request.args.get("scope", "personal")
        label = "My document defaults"
        if key.startswith("parish:"):
            parish = active_parish(db, owner)
            if (
                not parish
                or parish["owner_id"] != owner
                or key != "parish:" + parish["id"]
            ):
                abort(404)
            label = "Parish defaults · " + parish["name"]
        elif key.startswith("template:"):
            row = db.fetch_one(
                "select name from service_templates where id=? and user_id=?",
                (key[9:], owner),
            )
            if not row:
                abort(404)
            label = "Template defaults · " + row["name"]
        elif key != "personal":
            abort(404)
        current = _stored(db, owner, key)
        error = None
        if request.method == "POST":
            try:
                values = (
                    {} if request.form.get("action") == "reset" else _parse(current)
                )
            except ValueError as exc:
                error = str(exc)
            else:
                guard = "1"
                params = (owner, key, json.dumps(values))
                if key.startswith("parish:"):
                    guard = ACTIVE_OWNER
                    params += (parish["id"], owner)
                changed = db.execute(
                    """insert into planning_library(user_id,kind,key,data) select ?,'documents',?,? where """
                    + guard
                    + """
                  on conflict(user_id,kind,key) do update set data=excluded.data""",
                    params,
                )
                if not changed.changes:
                    abort(404)
                flash("Document defaults saved.", "success")
                return redirect(
                    url_for(
                        "main.document_defaults",
                        scope=None if key == "personal" else key,
                    )
                )
        return render_template(
            "documents.html",
            label=label,
            scope=key,
            values=current,
            options=OPTIONS,
            labels=LABELS,
            error=error,
        ), (400 if error else 200)

    @bp.get("/service/<int:service_id>/documents/<edition_id>.<extension>")
    @login_required
    def fixed_document(service_id, edition_id, extension):
        from .publication_routes import timestamp
        from .text_routes import send_document

        if extension not in {"pdf", "docx"}:
            abort(404)
        owner = g.user["id"]
        db = get_database_gateway()
        if not db.fetch_one(
            "select 1 from services where id=? and user_id=?", (service_id, owner)
        ):
            from .team_services import team_service

            team, service = team_service(service_id)
            if not team["can_edit"] or not db.fetch_one(
                "select 1 from service_approvals where service_id=? and edition_id=? and approved_at is not null",
                (service_id, edition_id),
            ):
                abort(404)
            owner = service["user_id"]
        edition = owner_fixed_edition(
            service_id,
            owner,
            edition_id,
            "word" if extension == "docx" else "pdf",
        )
        if not edition:
            abort(404)
        context = format_document(edition["context"], service_id)
        context["generated_at_display"] = timestamp(
            edition["created_at"], edition.get("zone")
        )
        context["layout"] = edition["layout"]
        context["audience"] = edition["audience"]
        return send_document(context, extension)

    @bp.route("/service/<int:service_id>/documents", methods=["GET", "POST"])
    @login_required
    def prepare_documents(service_id):
        owner = plan_owner(service_id)
        service, data = load_service_for_text(service_id, owner)
        if not service:
            abort(404)
        defaults = {**BASE, **layout_for(get_database_gateway(), owner, service_id)}
        metadata = read_metadata(service["planning_metadata"])
        ext = request.form.get("format", metadata.get("export_format", "pdf"))
        if ext not in ("pdf", "docx"):
            abort(400)
        dest = "word" if ext == "docx" else "pdf"
        values = defaults
        error = None
        if request.method == "POST":
            try:
                values = _parse(defaults, export=True)
            except ValueError as exc:
                error = str(exc)
        audience, selected = requested(request.form)
        review = resolve_edition(
            service_id, owner, dest, audience=audience, selected=selected, layout=values
        )
        if not review:
            return redirect(review_url(service_id, dest))
        context = format_document(review["context"], service_id)
        context["generated_at_display"] = review["generated_at_display"]
        context["layout"] = values
        context["audience"] = audience
        stamp = review["stamp"]
        if not error and request.form.get("action") == "download":
            if request.form.get("stamp") != stamp:
                error = "The service or document choices changed. Check this preview before downloading."
            elif review["blocked"]:
                error = "Correct the highlighted items in Plan before downloading."
            elif any(
                item["fingerprint"] not in request.form.getlist("accepted")
                for item in review["pending"]
            ):
                error = "Confirm each finding below for this download."
            else:
                from .text_routes import send_document

                return send_document(context, ext)
        day = service["service_date"]
        return (
            render_template(
                "documents.html",
                service_id=service_id,
                logo=defaults.get("logo"),
                label="Prepare documents",
                day=(
                    date.fromisoformat(day).strftime("%A, %B %-d, %Y")
                    if day
                    else "No date selected"
                ),
                values=values,
                options=OPTIONS,
                labels=LABELS,
                error=error,
                ext=ext,
                stamp=stamp,
                review=review,
                edition=review,
                audiences=audiences_for(review["context"].get("rite")),
                destination=dest,
                preview=render_text_export_html(context),
            ),
            200,
            {"Cache-Control": "private, no-store"},
        )
