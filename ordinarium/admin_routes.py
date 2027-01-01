import json
from datetime import datetime

from flask import flash, g, redirect, render_template, request, url_for

from .admin_store import (
    count_user_services,
    list_active_users,
    soft_delete_user,
    soft_delete_users,
    update_user_administration,
)
from .auth_session import login_required
from .error_pages import render_error
from .feature_flags import FEATURE_ADMIN, list_feature_flags, parse_feature_flags
from .user_store import get_user_by_email, get_user_by_id


def register_admin_routes(bp):
    def _require_admin():
        if not g.user or not g.user.has_feature(FEATURE_ADMIN):
            return render_error("Not found.", 404)
        return None

    @bp.route("/admin")
    @login_required
    def admin_index():
        guard = _require_admin()
        if guard:
            return guard
        rows = list_active_users()
        users = []
        for row in rows:
            users.append(
                {
                    "id": row["id"],
                    "first_name": row["first_name"] or "",
                    "last_name": row["last_name"] or "",
                    "email": row["email"] or "",
                    "feature_flags": parse_feature_flags(row["feature_flags"]),
                    "created_at": row["created_at"],
                    "last_accessed_at": row["last_accessed_at"],
                }
            )
        return render_template("admin.html", users=users)

    @bp.route("/admin/users/<int:user_id>", methods=["GET", "POST"])
    @login_required
    def admin_user_edit(user_id):
        guard = _require_admin()
        if guard:
            return guard
        user = get_user_by_id(user_id)
        if not user:
            return render_error("User not found.", 404)
        flags = parse_feature_flags(user["feature_flags"])
        if request.method == "POST":
            first_name = (request.form.get("first_name") or "").strip()
            last_name = (request.form.get("last_name") or "").strip()
            email = (request.form.get("email") or "").strip().lower()
            if not first_name or not last_name or not email:
                flash("Name and email are required.", "error")
                return redirect(url_for("main.admin_user_edit", user_id=user_id))
            existing = get_user_by_email(email)
            if existing and existing["id"] != user_id:
                flash("An account with this email already exists.", "error")
                return redirect(url_for("main.admin_user_edit", user_id=user_id))
            updated_flags = {}
            for entry in list_feature_flags():
                key = entry["key"]
                updated_flags[key] = bool(request.form.get(f"flag_{key}"))
            flags_payload = (
                json.dumps(updated_flags) if any(updated_flags.values()) else None
            )
            update_user_administration(
                user_id, first_name, last_name, email, flags_payload
            )
            flash("User updated.", "success")
            return redirect(url_for("main.admin_user_edit", user_id=user_id))
        service_count = count_user_services(user_id)
        return render_template(
            "admin_user.html",
            user_record=user,
            feature_flags=list_feature_flags(),
            enabled_flags=flags,
            service_count=service_count,
        )

    @bp.route("/admin/users/<int:user_id>/delete", methods=["POST"])
    @login_required
    def admin_user_delete(user_id):
        guard = _require_admin()
        if guard:
            return guard
        if user_id == g.user["id"]:
            flash("You cannot delete your own account.", "error")
            return redirect(url_for("main.admin_index"))
        count = soft_delete_user(user_id, datetime.utcnow().isoformat())
        if count == 1:
            flash("User deleted.", "success")
        else:
            flash(
                f"{count} deleted. Check the remaining accounts. Parish owners must transfer ownership before deletion.",
                "error",
            )
        return redirect(url_for("main.admin_index"))

    @bp.route("/admin/users/bulk-delete", methods=["POST"])
    @login_required
    def admin_users_bulk_delete():
        guard = _require_admin()
        if guard:
            return guard
        raw_ids = request.form.getlist("user_ids")
        user_ids = []
        for raw_id in raw_ids:
            try:
                user_ids.append(int(raw_id))
            except (TypeError, ValueError):
                continue
        user_ids = [user_id for user_id in user_ids if user_id != g.user["id"]]
        if not user_ids:
            flash("No users selected.", "error")
            return redirect(url_for("main.admin_index"))

        count = soft_delete_users(user_ids, datetime.utcnow().isoformat())
        if count == len(set(user_ids)):
            flash("Users deleted.", "success")
        else:
            flash(
                f"{count} deleted. Check the remaining accounts. Parish owners must transfer ownership before deletion.",
                "error",
            )
        return redirect(url_for("main.admin_index"))
