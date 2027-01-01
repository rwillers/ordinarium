"""Shared account limits, independent of the per-IP Worker limits."""

from flask import current_app

from .db import get_database_gateway

# Attempts and window length in seconds. A denied request never extends a window.
_LIMITS = {"login": (5, 60), "reset": (3, 900)}


def reserve_attempt(user_id, action):
    """Atomically reserve before hashing or sending, including concurrent requests."""
    limit, seconds = _LIMITS[action]
    try:
        allowed = _reserve(user_id, action, seconds, limit)
    except Exception:
        # Fail closed without exposing account existence or database details.
        current_app.logger.error("auth_account_limiter_unavailable action=%s", action)
        return False
    if not allowed:
        current_app.logger.warning("auth_account_limited action=%s", action)
    return allowed


def _reserve(user_id, action, seconds, limit):
    result = get_database_gateway().execute(
        """
        INSERT INTO auth_rate_windows (user_id, action, expires_at, attempts)
        VALUES (?, ?, unixepoch() + ?, 1)
        ON CONFLICT (user_id, action) DO UPDATE SET
          attempts = CASE WHEN expires_at <= unixepoch() THEN 1 ELSE attempts + 1 END,
          expires_at = CASE WHEN expires_at <= unixepoch()
                            THEN excluded.expires_at ELSE expires_at END
        WHERE expires_at <= unixepoch() OR attempts < ?
        """,
        (user_id, action, seconds, limit),
    )
    return result.changes == 1


def clear_login_attempts(user_id):
    # A reset may already have consumed its token. Never report it as failed
    # because a short-lived counter could not be cleared.
    try:
        get_database_gateway().execute(
            "DELETE FROM auth_rate_windows WHERE user_id=? AND action='login'",
            (user_id,),
        )
    except Exception:
        current_app.logger.error("auth_login_counter_clear_failed")
