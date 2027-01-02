"""Translate the date picker into a persisted service and enforce its calendar."""

from .offices import OFFICES
from .planning_time import ScheduleError
from .special import AST, choices

HANDLES = {"ash": "AshWednesday", "palm": "PalmSunday"}


def selection(value):
    if value.startswith("special:"):
        return AST, value.partition(":")[2] or "invalid"
    return value, None


def special_key(source):
    return ((source or {}).get("service_option_values") or {}).get("special.rite")


def configure(payload, requested=None, source=None):
    """Run before writes, including copies, parish templates and recurring dates."""
    inherited = special_key(source)
    if requested and source and inherited != requested:
        raise ScheduleError("Choose a template or service for this liturgy.")
    key = requested or inherited or special_key(payload)
    day = payload.get("service_date")
    available = choices(day) if day else {}
    if key:
        if payload["rite"] != AST or key not in available:
            raise ScheduleError(
                "Choose the appointed date for this liturgy or start a different service."
            )
        payload.setdefault("service_option_values", {})["special.rite"] = key
        payload.update(title=available[key], observance_handle=HANDLES[key])
    elif payload["rite"] not in OFFICES and {"friday", "saturday"}.intersection(
        available
    ):
        raise ScheduleError(
            "Choose the appointed liturgy or a Daily Office. Holy Eucharist is not celebrated on Good Friday or during the day on Holy Saturday."
        )
