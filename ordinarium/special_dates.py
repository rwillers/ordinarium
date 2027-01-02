"""Translate the date picker into a persisted service and enforce its calendar."""

from datetime import date
from . import pastoral
from .liturgical_observances import protected_annunciation
from .offices import OFFICES
from .planning_time import ScheduleError
from .special import AST, choices

HANDLES = {
    "ash": "AshWednesday",
    "palm": "PalmSunday",
    "maundy": "MaundyThursday",
    "friday": "GoodFriday",
    "saturday": "HolySaturday",
    "vigil": "EasterEve",
}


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
    if key in pastoral.TITLES and payload["rite"] == AST:
        payload.setdefault("service_option_values", {})["special.rite"] = key
        if not source and requested and {"friday", "saturday"}.intersection(available):
            payload["service_option_values"]["special." + key + "_communion"] = "no"
        pastoral.check_day((source or payload)["service_option_values"], day)
        payload["title"] = pastoral.TITLES[key]
        return
    if key:
        if payload["rite"] != AST or key not in available:
            raise ScheduleError(
                "Choose the appointed date for this liturgy or start a different service."
            )
        from .triduum import validate_time

        validate_time(key, payload.get("planning_metadata"), day)
        payload.setdefault("service_option_values", {})["special.rite"] = key
        payload.update(title=available[key], observance_handle=HANDLES[key])
        if key == "vigil":
            payload["season"] = "Easter"
    elif (
        day
        and payload.get("observance_handle") == "Annunciation"
        and protected_annunciation(date.fromisoformat(day))
    ):
        raise ScheduleError("Choose the fixed readings for Holy Week or Easter Week.")
    elif payload["rite"] not in OFFICES and {"friday", "saturday"}.intersection(
        available
    ):
        raise ScheduleError(
            "Choose the appointed liturgy or a Daily Office. Holy Eucharist is not celebrated on Good Friday or during the day on Holy Saturday."
        )
