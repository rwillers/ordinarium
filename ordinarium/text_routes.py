from datetime import date
from io import BytesIO

from flask import redirect, current_app, g, send_file

from .plan_access import plan_owner
from .auth_rate_limit import limiter
from .service_review import needs_review, review_url
from .auth_session import login_required
from .document_service_client import render_document
from .error_pages import render_error
from .home import coming_sunday
from .liturgical_calendar import resolve_season
from .service_defaults import DEFAULT_RITE
from .publication_routes import display_share
from .service_store import load_service_for_text
from .text_rendering import render_text_page
from .text_export import (
    build_docx_render_context,
    build_export_filename,
    build_text_export_context,
    render_docx_bytes,
    render_pdf_bytes,
    render_text_export_html,
)


def register_text_routes(bp):
    from .documents import register_documents

    register_documents(bp)

    @bp.route("/sample")
    def sample():
        return render_text_page(None, _sample_service(), {})

    @bp.route("/sample.pdf", defaults={"extension": "pdf"})
    @bp.route("/sample.docx", defaults={"extension": "docx"})
    @login_required
    @limiter.limit("10/minute")
    def sample_export(extension):
        return _export_service(extension, None, _sample_service(), {})

    @bp.route("/service/<int:service_id>/view")
    @login_required
    def service_view(service_id):
        saved_service, saved_data = load_service_for_text(
            service_id, plan_owner(service_id, read=True)
        )
        return render_text_page(
            service_id,
            saved_service,
            saved_data,
            user_id=plan_owner(service_id, read=True),
        )

    @bp.route("/service/<int:service_id>/export.docx")
    @login_required
    def service_export_docx(service_id):
        saved_service, saved_data = load_service_for_text(
            service_id, plan_owner(service_id)
        )
        return _export_service(
            "docx", service_id, saved_service, saved_data, plan_owner(service_id)
        )

    @bp.route("/service/<int:service_id>/export.pdf")
    @login_required
    def service_export_pdf(service_id):
        saved_service, saved_data = load_service_for_text(
            service_id, plan_owner(service_id)
        )
        return _export_service(
            "pdf", service_id, saved_service, saved_data, plan_owner(service_id)
        )

    @bp.route("/share/<share_uuid>", methods=["GET", "POST"])
    def shared_text(share_uuid):
        return display_share(share_uuid)


def _sample_service():
    sunday = coming_sunday(date.today())
    return {
        "service_date": sunday.isoformat(),
        "rite": DEFAULT_RITE,
        "season": resolve_season(sunday),
    }


def _export_service(
    extension, service_id, saved_service, saved_data, user_id=None, *, reviewed=False
):
    destination = "word" if extension == "docx" else "pdf"
    if (
        not reviewed
        and service_id
        and saved_service
        and needs_review(service_id, user_id, destination, (saved_service, saved_data))
    ):
        return redirect(review_url(service_id, destination))
    try:
        context = build_text_export_context(
            service_id,
            saved_service,
            saved_data,
            user_id=user_id,
            destination="pdf" if extension == "pdf" else "word",
        )
        if not context:
            return render_error("Service ID required to generate text.", 400)
        if service_id:
            from .documents import layout_for
            from .db import get_database_gateway

            context["layout"] = layout_for(get_database_gateway(), user_id, service_id)
        return send_document(context, extension)
    except Exception:
        current_app.logger.exception("Unable to prepare service %s", service_id)
        return render_error("Unable to prepare the document.", 503)


def send_document(context, extension):
    service_id = context.get("service_id")
    try:
        if extension == "pdf":
            content = _render_pdf_export(render_text_export_html(context))
            mimetype = "application/pdf"
        else:
            content = _render_docx_export(context)
            mimetype = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    except Exception as exc:
        current_app.logger.exception("Export failed for service %s", service_id)
        if extension == "docx" and service_id and isinstance(exc, RuntimeError):
            return render_error(str(exc), 503)
        return render_error(
            f"Unable to generate {extension.upper()} at this time.", 503
        )
    return send_file(
        BytesIO(content),
        mimetype=mimetype,
        as_attachment=True,
        download_name=build_export_filename(context, extension),
    )


def _render_docx_export(context):
    if current_app.config.get("DOCUMENT_SERVICE_URL"):
        return render_document("docx", {"context": build_docx_render_context(context)})
    return render_docx_bytes(context)


def _render_pdf_export(html_text):
    if current_app.config.get("DOCUMENT_SERVICE_URL"):
        return render_document("pdf", {"html": html_text})
    return render_pdf_bytes(html_text, base_url=current_app.root_path)
