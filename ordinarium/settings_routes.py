from .scripture_activation import web_retired
from flask import flash, g, redirect, render_template, request, url_for

from .auth_session import login_required
from .db import get_database_gateway
from .planning_defaults import check_zone
from .planning_routes import settings_context, save_personal_settings
from .feature_flags import FEATURE_PCO_SYNC, user_has_feature
from .pco_store import get_pco_connection
from .service_options import load_rite_options
from .user_store import get_user_by_id, update_user_settings
from .user_settings import (
    BIBLE_TRANSLATION_OPTIONS,
    GREETING_RESPONSE_OPTIONS,
    resolve_user_settings,
    validate_user_settings,
)


def register_settings_routes(bp):
    @bp.route("/settings", methods=["GET", "POST"])
    @login_required
    def settings():
        db = get_database_gateway()
        rite_options = load_rite_options()
        user_row = get_user_by_id(g.user["id"])
        settings_values = resolve_user_settings(user_row, rite_options)

        translations = tuple(
            t
            for t in BIBLE_TRANSLATION_OPTIONS
            if t != "WEB"
            or not web_retired()
            or settings_values["default_bible_translation"] == "WEB"
        )
        if request.method == "POST":
            posted_service_time = (
                request.form.get("default_service_time")
                or settings_values["default_service_time"]
            )
            updated_settings, error = validate_user_settings(
                request.form.get("default_rite"),
                request.form.get("default_bible_translation"),
                posted_service_time,
                request.form.get("greeting_response_form"),
                rite_options,
            )
            try:
                zone = check_zone(request.form.get("personal_zone", "").strip())
            except ValueError as exc:
                error = str(exc)
            if (
                updated_settings
                and updated_settings["default_bible_translation"] not in translations
            ):
                error = "Choose an available Bible translation."
            if error:
                flash(error, "error")
                settings_values = {
                    "default_rite": (request.form.get("default_rite") or "").strip(),
                    "default_bible_translation": (
                        request.form.get("default_bible_translation") or ""
                    ).strip()
                    or settings_values["default_bible_translation"],
                    "default_service_time": (
                        request.form.get("default_service_time") or ""
                    ).strip()
                    or settings_values["default_service_time"],
                    "greeting_response_form": (
                        request.form.get("greeting_response_form") or ""
                    ).strip()
                    or settings_values["greeting_response_form"],
                }
            else:
                update_user_settings(g.user["id"], updated_settings)
                if "personal_zone" in request.form:
                    save_personal_settings(
                        db, g.user["id"], zone, request.form.get("inherit_time") == "1"
                    )
                flash("Settings updated.", "success")
                return redirect(url_for("main.settings"))

        return render_template(
            "settings.html",
            rite_options=rite_options,
            bible_translation_options=translations,
            greeting_response_options=GREETING_RESPONSE_OPTIONS,
            settings_values=settings_values,
            settings_section="defaults",
            **settings_context(db, g.user["id"]),
        )

    @bp.get("/settings/connections")
    @login_required
    def settings_connections():
        pco_enabled = user_has_feature(g.user, FEATURE_PCO_SYNC)
        pco_connection = get_pco_connection(g.user["id"]) if pco_enabled else None
        return render_template(
            "integrations.html",
            pco_enabled=pco_enabled,
            pco_connection=pco_connection,
            settings_section="connections",
        )
