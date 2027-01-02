"""Generate finite, editable review rows. Saved patterns never create services."""

import calendar
from datetime import date, timedelta
import json
import uuid
from zoneinfo import available_timezones

from flask import g, redirect, render_template, request, url_for
from .auth_session import login_required
from .db import get_database_gateway
from .date_review import review
from .error_pages import render_error
from .liturgical_calendar import resolve_season
from .planning_defaults import template_choices, resolve_defaults
from .planning_time import validate_schedule
from .service_options import load_rite_options
from .service_defaults import DEFAULT_RITE


def days_for(form, weekday):
    weekdays = [weekday] if isinstance(weekday, int) else weekday
    start = date.fromisoformat(form["day"])
    if not 2 <= start.year <= 9998:
        raise ValueError("Choose a valid year.")
    span = form.get("span")
    step = timedelta(days=1)
    season = None
    if span == "day":
        return [start]
    if span == "month":
        start = start.replace(day=1)
        end = start.replace(day=calendar.monthrange(start.year, start.month)[1])
    elif span == "season":
        season = resolve_season(start)

        # Holy Week and Easter contain separately named days. Skip those
        # days without cutting off the rest of the season.
        def edge(day, direction):
            while True:
                candidate = day + direction
                if resolve_season(candidate) == season:
                    day = candidate
                elif (
                    resolve_season(candidate)
                    in (
                        "Ascension",
                        "Maundy Thursday",
                        "Trinity Sunday",
                        "Christ the King",
                    )
                    and resolve_season(candidate + direction) == season
                ):
                    day = candidate + direction
                else:
                    return day

        end = edge(start, step)
        start = edge(start, -step)
    elif span == "range":
        end = date.fromisoformat(form["end"])
    else:
        raise ValueError("Choose a date range.")
    if not 0 <= (end - start).days <= 366:
        raise ValueError("Choose an end date within a year of the first date.")
    days = [start + i * step for i in range((end - start).days + 1)]
    return [
        day
        for day in days
        if day.weekday() in weekdays and (not season or resolve_season(day) == season)
    ]


def read_pattern(form, rites, choices):
    weekday = form.get("weekday")
    if weekday in ("daily", "weekdays"):
        weekdays = list(range(7 if weekday == "daily" else 5))
    elif weekday == "custom":
        selected = set(form.getlist("selected_days"))
        if not selected or not selected <= set("0123456"):
            raise ValueError("Choose at least one day of the week.")
        weekdays = sorted(map(int, selected))
    else:
        weekday = form.get("weekday", type=int)
        if weekday not in range(7):
            raise ValueError("Select a weekday.")
        weekdays = [weekday]
    columns = ("time", "zone", "location", "base")
    values = [form.getlist(key) for key in columns]
    if not 1 <= len(values[0]) <= 8 or len({len(v) for v in values}) != 1:
        raise ValueError("Use one to eight complete service times.")
    slots = []
    for time, zone, location, base in zip(*values):
        template = next((item for item in choices if item["id"] == base), None)
        rite = template["rite"] if template else base
        if rite not in rites or not time:
            raise ValueError(
                "Choose a valid template or rite and time for each service."
            )
        slot = dict(
            time=time,
            zone=zone,
            location=location,
            rite=rite,
            template_id=base if template else "",
        )
        validate_schedule(None, slot)
        slots.append(slot)
    return dict(
        slots=slots,
        weekday=weekday,
        weekdays=weekdays,
        name=form.get("name", "").strip(),
        active=bool(form.get("active")),
    )


def register_recurrence(bp):
    @bp.route("/services/schedule", methods=["GET", "POST"])
    @login_required
    def schedule():
        db = get_database_gateway()
        owner = g.user["id"]
        choices = template_choices(db, owner)
        rites = load_rite_options()
        patterns = {
            r["key"]: json.loads(r["data"])
            for r in db.fetch_all(
                "select key,data from planning_library where user_id=? and kind='schedule' order by key",
                (owner,),
            )
        }
        key = request.values.get("pattern", "")
        if key and key not in patterns:
            return render_error("Schedule not found.", 404)
        try:
            if request.method == "POST":
                form = request.form
                if form.get("remove"):
                    db.execute(
                        "delete from planning_library where user_id=? and kind='schedule' and key=?",
                        (owner, key),
                    )
                    return redirect(url_for("main.schedule"))
                pattern = read_pattern(form, rites, choices)
                if form.get("save"):
                    if not 0 < len(pattern["name"]) <= 80:
                        raise ValueError(
                            "Give your schedule a name of up to 80 characters."
                        )
                    key = key or uuid.uuid4().hex
                    db.execute(
                        """insert into planning_library(user_id,kind,key,data) values (?,'schedule',?,?)
                       on conflict(user_id,kind,key) do update set data=excluded.data""",
                        (owner, key, json.dumps(pattern)),
                    )
                    return redirect(
                        url_for(
                            "main.schedule",
                            pattern=key,
                            day=form["day"],
                            span=form["span"],
                            end=form.get("end", ""),
                        )
                    )
                days = days_for(form, pattern["weekdays"])
                if not days:
                    raise ValueError("Choose a range that includes the selected days.")
                return review(
                    schedule=dict(
                        days=[day.isoformat() for day in days],
                        slots=pattern["slots"],
                        number=1,
                    )
                )
            day = date.fromisoformat(
                request.args.get("day") or date.today().isoformat()
            )
            rite = g.user.default_rite or DEFAULT_RITE
            _, meta = resolve_defaults(db, owner, rite)
            default = dict(
                rite=rite,
                template_id=meta.get("template_id", ""),
                time=meta.get("time", ""),
                zone=meta.get("zone", ""),
                location=meta.get("location", ""),
            )
            pattern = patterns.get(
                key,
                dict(
                    weekday=day.weekday() if request.args.get("day") else 6,
                    slots=[default],
                ),
            )
            return render_template(
                "schedule.html",
                patterns=patterns,
                key=key,
                pattern=pattern,
                day=day,
                choices=choices,
                rites=rites,
                zones=sorted(available_timezones()),
                weekdays=calendar.day_name,
                span=request.args.get("span")
                or ("day" if request.args.get("day") else "month"),
            )
        except (ValueError, OverflowError) as error:
            return render_error(str(error), 400)
