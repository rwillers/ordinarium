from datetime import datetime
from urllib.parse import urljoin, urlparse

from flask import (
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_login import login_user
from .account_throttle import clear_login_attempts, reserve_attempt
from .auth_rate_limit import limiter
from .auth_session import build_user
from .password_security import hash_password, verify_password
from .turnstile import turnstile_enabled, verify_turnstile_response
from .user_store import (
    create_user,
    get_user_by_email,
    record_user_login,
    update_user_password,
)

_LOGIN_ERROR = (
    "Invalid email or password. If you’ve tried several times, wait a minute "
    "before trying again."
)


def register_login_routes(bp):
    @bp.route("/login", methods=["GET", "POST"])
    @limiter.limit(lambda: current_app.config.get("RATELIMIT_LOGIN", "10/minute"))
    def login():
        if g.user:
            return redirect(url_for("main.index"))
        error = None
        if request.method == "POST":
            email = (request.form.get("email") or "").strip().lower()
            password = request.form.get("password") or ""
            if not email or not password:
                error = "Email and password are required."
            if not error and turnstile_enabled():
                token = request.form.get("cf-turnstile-response")
                verified, _ = verify_turnstile_response(
                    token, request.remote_addr, expected_action="login"
                )
                if not verified:
                    error = "Please verify you're human."
            if not error:
                user = get_user_by_email(email)
                if not user or not reserve_attempt(user["id"], "login"):
                    error = _LOGIN_ERROR
                else:
                    password_hash = user["password_hash"]
                    password_verification = verify_password(password_hash, password)
                    if not password_verification.valid:
                        error = _LOGIN_ERROR
                    elif password_verification.replacement_hash:
                        update_user_password(
                            user["id"], password_verification.replacement_hash
                        )
            if not error and user:
                clear_login_attempts(user["id"])
                record_user_login(user["id"], datetime.utcnow().isoformat())
                session.permanent = True
                login_user(build_user(user))
                next_url = request.form.get("next") or request.args.get("next")
                return redirect(_safe_redirect_target(next_url))
        if error:
            flash(error, "error")
        return render_template(
            "login.html",
            turnstile_site_key=(
                current_app.config.get("TURNSTILE_SITE_KEY")
                if turnstile_enabled()
                else None
            ),
            turnstile_action="login",
        )

    @bp.route("/signup", methods=["GET", "POST"])
    @limiter.limit(lambda: current_app.config.get("RATELIMIT_SIGNUP", "10/minute"))
    def signup():
        if g.user:
            return redirect(url_for("main.services"))
        error = None
        if request.method == "POST":
            first_name = (request.form.get("first_name") or "").strip()
            last_name = (request.form.get("last_name") or "").strip()
            email = (request.form.get("email") or "").strip().lower()
            password = request.form.get("password") or ""
            if not first_name or not last_name or not email or not password:
                error = "All fields are required."
            elif len(password) < 8:
                error = "Password must be at least 8 characters."
            elif get_user_by_email(email):
                error = "An account with this email already exists."
            if not error and turnstile_enabled():
                token = request.form.get("cf-turnstile-response")
                verified, _ = verify_turnstile_response(
                    token, request.remote_addr, expected_action="signup"
                )
                if not verified:
                    error = "Please verify you're human."
            if not error:
                now = datetime.utcnow().isoformat()
                user = create_user(
                    first_name,
                    last_name,
                    email,
                    hash_password(password),
                    now,
                )
                session.permanent = True
                login_user(build_user(user))
                flash(
                    "Your account is ready. Review your settings to match your needs, or keep the defaults.",
                    "info",
                )
                return redirect(url_for("main.settings"))
        if error:
            flash(error, "error")
        return render_template(
            "signup.html",
            turnstile_site_key=(
                current_app.config.get("TURNSTILE_SITE_KEY")
                if turnstile_enabled()
                else None
            ),
            turnstile_action="signup",
        )


def _safe_redirect_target(target, fallback_endpoint="main.index"):
    if not target:
        return url_for(fallback_endpoint)
    if target.startswith(("//", "\\\\")):
        return url_for(fallback_endpoint)
    host_url = request.host_url
    ref_url = urlparse(host_url)
    test_url = urlparse(urljoin(host_url, target))
    if test_url.scheme not in ("http", "https"):
        return url_for(fallback_endpoint)
    if ref_url.netloc != test_url.netloc:
        return url_for(fallback_endpoint)
    safe_path = test_url.path
    if test_url.query:
        safe_path = f"{safe_path}?{test_url.query}"
    if test_url.fragment:
        safe_path = f"{safe_path}#{test_url.fragment}"
    return safe_path
