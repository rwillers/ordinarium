"""Optional planner links within one personal or parish workspace, BCP p. 559."""

from datetime import date, timedelta
from .liturgical_dates import easter_date
from .plan_tokens import parse_json_object
from .planning_time import read_metadata, ScheduleError

RITES = ("maundy", "friday", "saturday", "vigil")
LINK = ("Triduum services", {"no": "Keep separate", "yes": "Link this service"})


def validate_time(slug, metadata, day):
    clock = read_metadata(metadata).get("time")
    if not clock:
        return
    if slug == "vigil":
        civil = date.fromisoformat(day) if isinstance(day, str) else day
        if (civil.weekday() == 5 and clock < "16:00") or (
            civil.weekday() == 6 and clock >= "09:00"
        ):
            raise ScheduleError(
                "Choose a time after sunset on Holy Saturday or before sunrise on Easter Day."
            )
    if slug == "maundy" and clock < "16:00":
        raise ScheduleError("Choose an evening time for Maundy Thursday.")


def links(db, owner, service_id, day, options):
    if (
        options.get("special.rite") not in RITES
        or options.get("special.linked") != "yes"
    ):
        return []
    easter = easter_date(date.fromisoformat(day).year)
    scope = (
        "user_id=?"
        if owner > 0
        else """user_id in (select resource_id from workspace_resources where parish_id=(
        select parish_id from workspace_resources where resource_id=?))"""
    )
    rows = db.fetch_all(
        f"""select id,title,service_date,planning_metadata,service_option_values
        from services where {scope} and id!=? and service_date between ? and ?
        order by service_date,json_extract(planning_metadata,'$.time'),id""",
        (
            owner,
            service_id,
            (easter - timedelta(days=3)).isoformat(),
            easter.isoformat(),
        ),
    )
    result = []
    for row in rows:
        other = parse_json_object(row["service_option_values"])
        if other.get("special.rite") in RITES and other.get("special.linked") == "yes":
            result.append(
                dict(
                    id=row["id"],
                    title=row["title"],
                    day=row["service_date"],
                    time=read_metadata(row["planning_metadata"]).get("time"),
                )
            )
    return result
