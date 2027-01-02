"""Private service coverage over Ordinarium's public liturgical calendar."""

from calendar import monthrange
from collections import defaultdict
from datetime import date, timedelta
import json

from flask import g, render_template, request

from .auth_session import login_required
from .db import get_database_gateway
from .error_pages import render_error
from .liturgical_calendar import resolve_observance_options, resolve_season
from .planning_time import read_metadata


def schedules(db, owner):
    rows = db.fetch_all(
        "select key,data from planning_library where user_id=? and kind='schedule' and json_extract(data,'$.active')=1 order by key",
        (owner,),
    )
    return [dict(json.loads(row["data"]), key=row["key"]) for row in rows]


def missing_slots(day, services, patterns):
    """One service covers only one simultaneous slot within a pattern."""
    missing = []
    for pattern in patterns:
        if day.weekday() not in pattern.get("weekdays", [pattern.get("weekday")]):
            continue
        remaining = list(services)
        for slot in pattern["slots"]:
            for index, service in enumerate(remaining):
                saved = read_metadata(service["planning_metadata"])
                if (
                    all(
                        (saved.get(key) or "") == (slot.get(key) or "")
                        for key in ("time", "zone", "location")
                    )
                    and service["rite"] == slot["rite"]
                ):
                    remaining.pop(index)
                    break
            else:
                missing.append(dict(slot, pattern=pattern["key"], name=pattern["name"]))
    return sorted(missing, key=lambda slot: slot["time"])


def register_planning_calendar(bp):
    @bp.get("/services/calendar")
    @login_required
    def planning_calendar():
        today = date.today()
        month = request.args.get("month", today.strftime("%Y-%m"))
        try:
            first = date.fromisoformat(month + "-01")
            if first.isoformat()[:7] != month:
                raise ValueError
        except ValueError:
            return render_error("Choose a month in YYYY-MM format.", 400)
        last = first.replace(day=monthrange(first.year, first.month)[1])
        db = get_database_gateway()
        owner = g.user["id"]
        patterns = schedules(db, owner)
        rows = db.fetch_all(
            """select id,title,service_date,rite,planning_metadata from services
            where user_id=? and service_date between ? and ?
            order by service_date,json_extract(planning_metadata,'$.time'),id""",
            (owner, first.isoformat(), last.isoformat()),
        )
        by_day = defaultdict(list)
        for row in rows:
            by_day[row["service_date"]].append(
                dict(row, planning_metadata=read_metadata(row["planning_metadata"]))
            )
        days = []
        for number in range(1, last.day + 1):
            day = first.replace(day=number)
            planned = by_day[day.isoformat()]
            missing = missing_slots(day, planned, patterns) if day >= today else []
            observances = resolve_observance_options(day)
            days.append(
                dict(
                    date=day,
                    season=resolve_season(day),
                    planned=planned,
                    missing=missing,
                    names=[item.name or item.alternative_name for item in observances],
                    important=bool(
                        planned or missing or observances or day.weekday() == 6
                    ),
                )
            )
        return render_template(
            "planning_calendar.html",
            days=days,
            first=first,
            today=today,
            previous_year=(
                first.replace(year=first.year - 1).isoformat()[:7]
                if first.year > 1
                else None
            ),
            following_year=(
                first.replace(year=first.year + 1).isoformat()[:7]
                if first.year < 9999
                else None
            ),
            previous=(
                (first - timedelta(days=1)).isoformat()[:7]
                if first > date.min
                else None
            ),
            following=(
                (last + timedelta(days=1)).isoformat()[:7] if last < date.max else None
            ),
        )
