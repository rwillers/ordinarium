"""Resolve Office placements once for planning, worship and document editions."""

from datetime import date, datetime, timedelta
from .db import get_database_gateway
from .liturgical_calendar import resolve_observance
from .office_plan import ROLES
from .offices import readings, COMPLINE
from .office_lectionary import _APOCRYPHA
from .scripture import FULL_TEXT
from .psalter import psalm_text, portions


def collect(day, handle):
    # BCP pp. 22, 49. Carry forward the latest Sunday or Principal Feast.
    db = get_database_gateway()
    for offset in range(1 + (day.weekday() + 1) % 7):
        candidate = day - timedelta(days=offset)
        observed = resolve_observance(candidate, handle if not offset else None)
        if (
            offset
            and candidate.weekday() != 6
            and (not observed or observed.style != "Principal")
        ):
            continue
        for proper in observed.propers if observed else ():
            row = db.fetch_one(
                "select text from texts where type='collect' and filter_type='proper' and filter_content=? order by default_order,id limit 1",
                (proper,),
            )
            if row and row["text"]:
                return row["text"]
    return "*The Officiant prays the Collect of the Day.*"


def lesson_text(ref):
    if ref.startswith(_APOCRYPHA):
        response = "Here ends the Reading."
    else:
        response = "The Word of the Lord.\n\n**Thanks be to God.**"
    return f"A Reading from **{ref}**\n\n{response}"


def resolve_items(
    items, service, options, destination, *, planning=False, details=False
):
    from .office_canticles import canticle_texts
    from .office_prayers import prayer_texts

    rite = service["rite"]
    handle = service.get("observance_handle")
    day = (
        date.fromisoformat(service["service_date"])
        if service.get("service_date")
        else None
    )
    refs = {}
    texts = {}
    if day:
        if rite == COMPLINE:
            from .compline import compline_texts

            texts.update(compline_texts(day, options))
        else:
            texts.update(prayer_texts(rite, day, options))
            texts.update(canticle_texts(rite, day, options, handle=handle))
            texts["collect"] = collect(day, handle)
        try:
            refs = readings(rite, day, options, handle)
            for key, ref in sorted(refs.items()):
                if key == "psalm":
                    heading = (
                        ref
                        if ref.lower().startswith(("psalm", "ps "))
                        else ("Psalm " if len(portions(ref)) == 1 else "Psalms ") + ref
                    )
                    texts[key] = f"**{heading} · New Coverdale Psalter**"
                    if destination in FULL_TEXT["NEW_COVERDALE"]:
                        texts[key] += "\n\n" + psalm_text(
                            ref,
                            gloria=(
                                "end"
                                if rite == COMPLINE
                                else options.get("office.gloria", "end")
                            ),
                        )
                else:
                    texts[key] = lesson_text(ref)
                    if rite == COMPLINE:
                        texts[key] = (
                            f"**{ref}**\n\nThe Word of the Lord.\n\n**Thanks be to God.**"
                        )
        except ValueError:
            texts["psalm"] = "*Error: No compatible Office readings found.*"
        if "lesson_2" not in refs:
            texts.pop("canticle_2", None)
        if options.get("office.sermon", "none") != "none":
            texts["sermon"] = "*The Sermon is preached.*"
    else:
        texts = {
            role: "*Choose a date to see the text.*" for role in ROLES[rite].values()
        }
    rows = []
    for original in items:
        row = dict(original)
        role = ROLES[rite].get(row["token"])
        if role:
            row["office_role"] = role
            row["text"] = texts.get(role) or ""
            if not row["text"]:
                continue
            if details and role in refs:
                row["document_reading"] = dict(
                    key=role,
                    reference=refs[role],
                    full=role == "psalm" and destination in FULL_TEXT["NEW_COVERDALE"],
                    source=(
                        "New Coverdale Psalter"
                        if role == "psalm"
                        else (
                            "Compline"
                            if rite == COMPLINE
                            else "Daily Office lectionary"
                        )
                    ),
                )
        if planning or not row.get("disabled"):
            rows.append(row)
    position = options.get("office.sermon")
    if options.get("office.mission") == "litany":
        position = "lessons"
    if position in ("lessons", "prayers", "end"):
        sermon = next((r for r in rows if r.get("office_role") == "sermon"), None)
        anchors = (
            ("canticle_1", "canticle_2", "lesson_1", "lesson_2")
            if position == "lessons"
            else ("intercessions", "mission", "weekday_collect", "collect")
        )
        if sermon:
            rows.remove(sermon)
            if position == "end":
                rows.append(sermon)
                return rows
            index = max(
                (i + 1 for i, r in enumerate(rows) if r.get("office_role") in anchors),
                default=len(rows),
            )
            rows.insert(index, sermon)
    return rows


def render_office(items, service, options, destination, metadata, details):
    rows = resolve_items(items, service, options, destination, details=details)
    if not rows:
        return None
    if not metadata:
        return rows
    raw = service.get("service_date")
    rite = service["rite"]
    title = service.get("title") or ""
    return dict(
        title="The Daily Office",
        rite=rite,
        service_title="" if title == rite else title.removeprefix(rite + " · "),
        service_date=raw,
        service_date_display=(
            date.fromisoformat(raw).strftime("%A, %B %-d, %Y") if raw else ""
        ),
        generated_at_display=datetime.now().strftime("%B %-d, %Y at %-I:%M %p"),
        service_option_values=options,
        ordinaries=rows,
    )
