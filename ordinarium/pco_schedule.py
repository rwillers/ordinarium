"""Resolve each new plan against its service's own local calendar date."""

from .planning_time import read_metadata, offset_for


def creation_schedule(service, fields, defaults=None):
    defaults = defaults or {}
    saved = read_metadata(service["planning_metadata"])
    day = service["service_date"]
    clock = str(
        fields.get("pco_plan_time")
        or saved.get("time")
        or defaults.get("pco_plan_time")
        or "10:00"
    )
    zone = saved.get("zone") or str(fields.get("pco_plan_zone") or "")
    fold = fields.get(
        "pco_plan_fold", saved.get("fold") if clock == saved.get("time") else None
    )
    if zone:
        offset = offset_for(day, {"time": clock, "zone": zone, "fold": fold})
    else:
        # Legacy clients can still supply an explicit offset for undated-time records.
        raw = fields.get("pco_plan_tz_offset", defaults.get("pco_plan_tz_offset"))
        try:
            offset = int(str(raw))
        except ValueError:
            raise ValueError("Choose a time zone for the plan.") from None
        if abs(offset) > 840:
            raise ValueError("Invalid time zone offset.")
        offset_for(day, {"time": clock, "zone": "UTC"})
    if offset is None:
        raise ValueError("Choose a plan date and time.")
    hours, minutes = divmod(abs(offset), 60)
    utc = f"UTC{'-' if offset > 0 else '+'}{hours:02}:{minutes:02}"
    return {
        "date": day,
        "time": clock,
        "zone": zone,
        "offset": offset,
        "fold": fold,
        "label": f"{clock} {zone} ({utc})".replace("  ", " "),
        "revision": service["revision"],
    }
