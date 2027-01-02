"""Calendar and planning context for the home page."""

from datetime import timedelta

from .liturgical_calendar import resolve_observance, resolve_season
from .planning_calendar import schedules, missing_slots
from .planning_time import read_metadata
from .service_formatting import format_services
from .service_planning import _resolve_collect_text

LOOKAHEAD = timedelta(weeks=6)
PRAYER_TAGS = {
    "Advent": "Advent",
    "Christmastide": "Christmas",
    "Epiphanytide": "Epiphany",
    "Lent": "Lent",
    "Holy Week": "Holy Week",
    "Easter": "Easter",
    "Pentecost": "Pentecost",
    "Ordinary Time": "Trinity Season",
    "Trinity Sunday": "Trinity Season",
}


def coming_sunday(today):
    return today + timedelta(days=6 - today.weekday())


def sunday_context(db, sunday):
    observance = resolve_observance(sunday)
    season = resolve_season(sunday)
    return {
        "date": sunday,
        "season": season,
        "observance": observance,
        "collect": (
            _resolve_collect_text(db, list(observance.propers)) if observance else None
        ),
        "prayer_tag": PRAYER_TAGS.get(season),
    }


def planning_context(db, user_id, today, sunday):
    # Keep the short preview, but never hide another service on Sunday.
    rows = db.fetch_all(
        """
        with upcoming as (
            select id, title, season, service_date, rite, planning_metadata, observance_handle, updated_at
            from services where user_id=? and service_date >= ?
        )
        select * from upcoming where service_date=? or id in (
            select id from upcoming order by service_date, json_extract(planning_metadata,'$.time'), id limit 3
        ) order by service_date, json_extract(planning_metadata,'$.time'), id
        """,
        (user_id, today.isoformat(), sunday.isoformat()),
    )
    services = format_services(rows, long_date=True)
    planned = db.fetch_all(
        "select service_date,rite,planning_metadata from services where user_id=? and service_date between ? and ?",
        (user_id, today.isoformat(), (today + LOOKAHEAD).isoformat()),
    )
    patterns = schedules(db, user_id)
    missing = []
    if patterns:
        for offset in range(LOOKAHEAD.days + 1):
            day = today + timedelta(days=offset)
            existing = [r for r in planned if r["service_date"] == day.isoformat()]
            for slot in missing_slots(day, existing, patterns):
                missing.append(
                    dict(
                        slot,
                        day=day,
                        check=any(
                            slot["rite"] == r["rite"]
                            and not read_metadata(r["planning_metadata"]).get("time")
                            for r in existing
                        ),
                    )
                )
            if len(missing) >= 4:
                break
    first_run = not services and not db.fetch_one(
        "select id from services where user_id=? limit 1", (user_id,)
    )
    return {
        "first_run": first_run,
        "missing_services": missing[:4],
        "upcoming_services": services,
        "looking_ahead": _looking_ahead(
            today, sunday, {row["service_date"] for row in planned}
        ),
    }


def _looking_ahead(today, sunday, planned):
    dates = []
    for offset in range(LOOKAHEAD.days + 1):
        day = today + timedelta(days=offset)
        if day == sunday or day.isoformat() in planned:
            continue
        observance = resolve_observance(day)
        if not observance:
            continue
        if (
            day.weekday() == 6
            or observance.style == "Principal"
            or observance.handle
            in {"ChristmasEve", "AshWednesday", "MaundyThursday", "GoodFriday"}
        ):
            dates.append((day, observance.name or observance.alternative_name))
            if len(dates) == 5:
                break
    return dates
