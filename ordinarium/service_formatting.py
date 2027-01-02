from datetime import date

from .planning_time import read_metadata
from .liturgical_calendar import resolve_observance


def full_date(value):
    """Format a service's local calendar day without a time zone conversion."""
    try:
        day = value if isinstance(value, date) else date.fromisoformat(value)
    except (TypeError, ValueError):
        return value or "Undated"
    return f"{day:%A, %B} {day.day}, {day.year}"


def format_services(services, *, long_date=True):
    formatted = []
    for service in services:
        updated_at = None
        if hasattr(service, "keys") and "updated_at" in service.keys():
            updated_at = service["updated_at"]
        display_date = service["service_date"]
        parsed_date = None
        try:
            parsed_date = date.fromisoformat(service["service_date"])
            display_date = (
                full_date(parsed_date)
                if long_date
                else f"{parsed_date.month}/{parsed_date.day}/{parsed_date.year}"
            )
        except (TypeError, ValueError):
            pass
        schedule = read_metadata(dict(service).get("planning_metadata"))
        when = " · ".join(
            filter(None, (schedule.get("time"), schedule.get("location")))
        )
        if when and display_date:
            display_date += " · " + when
        title = None
        observance_handle = service["observance_handle"]
        if service["service_date"] and parsed_date:
            try:
                observance = resolve_observance(parsed_date, observance_handle)
            except ValueError:
                observance = None
            if observance:
                title = observance.name or observance.alternative_name
        special = dict(service).get("special")
        if not title or special:
            title = service["title"]
        formatted.append(
            {
                "id": service["id"],
                "special": special,
                "title": title or "Untitled Service",
                "service_date": service["service_date"],
                "display_date": display_date,
                "season": service["season"],
                "rite": service["rite"],
                "updated_at": updated_at,
                "planning_metadata": schedule,
                "schedule_label": when,
                "export_format": schedule.get("export_format"),
            }
        )
    return formatted
