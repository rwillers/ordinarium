"""Keep existing WEB choices readable. Retire the picker only after a real success."""

from flask import current_app, has_app_context
from .db import get_database_gateway


def web_retired():
    if not has_app_context() or not current_app.config["WEB_DISABLED"]:
        return False
    return bool(
        get_database_gateway().fetch_one(
            "SELECT 1 FROM scripture_activation WHERE source='ESV'"
        )
    )


def confirm_preview():
    if current_app.config["WEB_DISABLED"] and not web_retired():
        get_database_gateway().execute(
            "INSERT OR IGNORE INTO scripture_activation(source) VALUES ('ESV')"
        )
