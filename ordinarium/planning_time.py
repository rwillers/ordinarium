"""Local service times remain wall-clock times across offset changes."""

import json
import re
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


class ScheduleError(ValueError):
    """A validation message intended for the planner."""

    def __init__(self, user_message):
        self.user_message = user_message
        super().__init__(user_message)


def read_metadata(value):
    if isinstance(value, dict):
        return dict(value)
    data = json.loads(value or "{}")
    return data if isinstance(data, dict) else {}


def validate_schedule(service_date, metadata, *, can_choose_fold=True):
    from .service_formatting import full_date

    for field in ("time", "zone", "location"):
        metadata[field] = (metadata.get(field) or "").strip()
    if len(metadata["location"]) > 100:
        raise ScheduleError("Use a location of 100 characters or fewer.")
    clock = metadata["time"]
    if clock and not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", clock):
        raise ScheduleError("Choose a valid service time.")
    if clock and not metadata["zone"]:
        raise ScheduleError("Choose a time zone for the service.")
    if metadata["zone"]:
        try:
            zone = ZoneInfo(metadata["zone"])
        except (ZoneInfoNotFoundError, ValueError):
            raise ScheduleError(
                "Choose a valid time zone, such as America/New_York."
            ) from None
    if not clock or not service_date:
        metadata.pop("fold", None)
        return
    day = date.fromisoformat(str(service_date))
    wall = datetime.fromisoformat(f"{day}T{clock}")
    options = [wall.replace(tzinfo=zone, fold=index) for index in (0, 1)]
    if (
        options[0].astimezone(timezone.utc).astimezone(zone).replace(tzinfo=None)
        != wall
    ):
        raise ScheduleError(
            f"{clock} does not exist on {full_date(day)} in this zone. Choose another time."
        )
    if options[0].utcoffset() != options[1].utcoffset():
        if str(metadata.get("fold")) not in ("0", "1"):
            action = (
                "Choose the first or second occurrence."
                if can_choose_fold
                else "Choose another time."
            )
            raise ScheduleError(f"{clock} occurs twice on {full_date(day)}. {action}")
        metadata["fold"] = int(metadata["fold"])
    else:
        metadata.pop("fold", None)


def offset_for(service_date, metadata):
    values = read_metadata(metadata)
    validate_schedule(service_date, values)
    if not service_date or not values["time"]:
        return None
    start = datetime.fromisoformat(f"{service_date}T{values['time']}").replace(
        tzinfo=ZoneInfo(values["zone"]), fold=values.get("fold", 0)
    )
    return -int(start.utcoffset().total_seconds() / 60)


def register_schedule_context(bp):
    from flask import g, request
    from .db import get_database_gateway

    @bp.context_processor
    def service_schedule():
        service_id = (request.view_args or {}).get("service_id")
        if (
            service_id
            and getattr(g, "user", None)
            and request.path.startswith("/service/")
        ):
            row = get_database_gateway().fetch_one(
                "select planning_metadata from services where id=? and user_id=?",
                (service_id, g.get("plan_owner", g.user["id"])),
            )
            if row:
                return {"planning_metadata": read_metadata(row["planning_metadata"])}
        return {"planning_metadata": {}}
