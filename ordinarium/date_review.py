"""Resolve the same inputs on review and confirmation. Never trust a posted preview."""

from datetime import date
from hashlib import sha256
import json
import uuid

from flask import current_app, flash, g, redirect, render_template, request, url_for
from itsdangerous import BadSignature, URLSafeTimedSerializer

from .auth_session import login_required
from .db import get_database_gateway
from .error_pages import render_error
from .liturgical_calendar import resolve_observance_options, resolve_season
from .offices import OFFICES, office_title, review_office
from .plan_lessons import _resolve_lesson_references
from .planning_defaults import resolve_request_defaults
from .planning_time import ScheduleError, validate_schedule
from .service_copy import (
    COPY_FIELDS,
    REUSABLE,
    create_service_from_copy,
    load_service_copy_source,
    service_copy_rite,
)
from .seasonal import apply_season, presets
from .special_dates import configure, selection, special_key
from .service_defaults import DEFAULT_RITE
from .service_options import load_rite_options
from .service_store import blank_service_payload, create_service
from .text_overrides import load_user_text_overrides, resolve_text_override


def fingerprint(data):
    return sha256(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()


def appointments(db, owner):
    # One catalogue per request, even for a season's worth of dates.
    overrides = load_user_text_overrides(owner)
    catalogue = {}
    for row in db.fetch_all(
        """select id,type,filter_type,filter_content,text,title,detailed_title,default_order
        from texts where type in ('proper_preface','acclamation','collect')
        order by id"""
    ):
        key = row["type"]
        value = resolve_text_override(row, overrides)["text"]
        catalogue[key, str(row["id"])] = value
        if row["filter_type"] == "proper":
            k = (key, "proper", row["filter_content"])
            catalogue.setdefault(k, []).append((row["default_order"] or 0, value))
        elif row["filter_type"] in ("season", "occasion"):
            catalogue.setdefault((key, row["filter_content"]), value)
        elif (row["filter_type"], row["filter_content"]) in (
            ("other", "At Any Time"),
            ("day", "The Lord’s Day"),
        ):
            catalogue.setdefault((key, None), value)
    return catalogue


def liturgy(row, catalogue, observance):
    payload = row["payload"]
    source = row["source"] or {}
    fields = row["fields"]
    lessons = source.get("lesson_overrides", {}) if "lesson_overrides" in fields else {}
    propers = source.get("proper_overrides", {}) if "proper_overrides" in fields else {}
    refs = _resolve_lesson_references(
        payload["service_date"], payload["observance_handle"]
    )
    slug = special_key(payload)
    options = (
        source.get("service_option_values", {})
        if "service_option_values" in fields
        else {}
    )
    from . import pastoral, special

    if slug in pastoral.TITLES:
        settings = {**payload.get("service_option_values", {}), **options}
        rite = special.module(slug)
        occasion = pastoral.preface(slug, settings)
        payload["title"] = pastoral.display_title(settings, payload["title"])
        if hasattr(rite, "appointments"):
            row["fixed_readings"] = True
            result = []
            appointments = rite.appointments(settings)
            labels = {
                "first_lesson": "lesson_1",
                "second_lesson": "lesson_2",
                "psalm": "psalm",
                "gospel": "gospel",
                "reading": "gospel",
            }
            for part in rite.sequence(settings):
                key = part if isinstance(part, str) else part[0]
                if key in labels:
                    slot = labels[key]
                    result.append(
                        (slot.replace("_", " ").title(), appointments[slot], False)
                    )
                elif key in ("second_psalm", "delayed_lesson"):
                    result.append((part[1], part[2].strip("*"), False))
            if rite.uses_communion(settings):
                result.append(
                    ("Preface", catalogue.get(("proper_preface", occasion)), False)
                )
            return result
    if slug == "vigil":
        from .vigil_lessons import DATA, selection

        result = [(DATA[n - 1][0], DATA[n - 1][1], False) for n in selection(options)]
        result.extend(
            [("Epistle", "Romans 6:3–11", False), ("Gospel", "Matthew 28:1–10", False)]
        )
        return result
    order = options.get("special.order", "both")
    if slug in ("palm", "friday", "saturday"):
        from .passion import appointments

        fixed, _ = appointments(
            {**options, "special.rite": slug}, payload["service_date"]
        )
        refs.update(fixed)
        lessons = {key: value for key, value in lessons.items() if key not in fixed}
    if slug == "palm":
        entry = ("Triumphal Entry Gospel", refs.pop("procession_gospel"), False)
        if order == "palms":
            return [entry]
    result = [
        (key.replace("_", " ").title(), lessons.get(key) or ref, bool(lessons.get(key)))
        for key, ref in refs.items()
    ]
    if slug in ("palm", "friday"):
        result[-1] = ("Passion Gospel", refs["gospel"], False)
        if slug == "palm" and order != "eucharist":
            result.insert(0, entry)
    for key, label, kind in (
        ("collect_of_the_day", "Collect", "collect"),
        ("proper_preface", "Preface", "proper_preface"),
        ("acclamation", "Acclamation", "acclamation"),
    ):
        if slug in pastoral.TITLES and kind == "proper_preface":
            if not rite.uses_communion(settings):
                continue
            if occasion:
                result.append((label, catalogue.get((kind, occasion)), False))
                continue
        if slug in ("friday", "saturday") and kind == "proper_preface":
            continue
        if slug and kind == "acclamation" and order != "eucharist":
            continue
        if (
            slug == "ash"
            and kind == "proper_preface"
            and options.get("special.communion") == "no"
        ):
            continue
        if slug in ("friday", "saturday") and kind == "collect":
            from .special import module

            text = next(
                part[2]
                for part in module(slug).sequence(options)
                if isinstance(part, tuple) and part[0].endswith("_collect")
            )
            result.append((label, text.split("\n\n")[-1].replace("**", ""), False))
            continue
        replacement = None if slug and kind == "proper_preface" else propers.get(key)
        if replacement:
            value = catalogue.get((kind, str(replacement)))
            if not value:
                row["errors"].append(
                    f"The copied {label.lower()} is unavailable. Remove proper overrides to continue."
                )
        elif kind == "collect":
            value = None
            for proper in observance.propers if observance else ():
                matches = catalogue.get((kind, "proper", proper))
                if matches:
                    value = min(matches, key=lambda item: item[0])[1]
                    break
        else:
            value = catalogue.get((kind, payload["season"])) or catalogue.get(
                (kind, None)
            )
        result.append((label, value, bool(replacement)))
    return result


def initial_specs(form):
    multiple = form.get("add_mode") == "multiple"
    dates = form.getlist("service_dates" if multiple else "service_date")
    handles = form.getlist("observance_handles" if multiple else "observance_handle")
    if multiple and (
        len(dates) != form.get("multi_count", type=int)
        or not 2 <= len(dates) <= 10
        or (handles and len(handles) != len(dates))
    ):
        raise ValueError("Check the number of dates and observances.")
    if not multiple and len(dates) != 1:
        raise ValueError("Choose a service date.")
    values = {
        k: form[k]
        for k in (
            "rite",
            "mode",
            "template_id",
            "template_suggested",
            "from_service_id",
            "time",
            "zone",
            "location",
            "fold",
            "export_format",
        )
        if k in form
    }
    values["fields"] = form.getlist("fields") or (
        [] if form.get("selective") else list(REUSABLE)
    )
    return [
        dict(values, day=day, handle=handles[i] if handles else "")
        for i, day in enumerate(dates)
    ]


def resolve_rows(db, owner, specs):
    catalogue = appointments(db, owner)
    rules = presets(db, owner)
    titles = (
        {
            f"text:{r['id']}": r["title"]
            for r in db.fetch_all(
                "select id,coalesce(nullif(detailed_title,''),title) as title from texts where type='ordinarium'"
            )
        }
        if rules
        else {}
    )
    rites = load_rite_options()
    sources = {}
    rows = []
    for index, spec in enumerate(specs):
        day = date.fromisoformat(spec["day"])
        if not 2 <= day.year <= 9998:
            raise ValueError("Choose a valid year.")
        rite, requested = selection(spec.get("rite") or DEFAULT_RITE)
        if rite not in rites:
            raise ValueError("Choose a supported rite.")
        mode = spec.get("mode", "defaults")
        if mode not in ("defaults", "copy", "template"):
            raise ValueError("Choose a service source.")
        cache_key = fingerprint(
            {k: v for k, v in spec.items() if k not in ("day", "handle")}
        )
        if cache_key not in sources:
            source, meta = resolve_request_defaults(db, owner, rite, spec)
            if mode == "copy":
                source = load_service_copy_source(
                    db, spec.get("from_service_id"), owner
                )
                if not source or service_copy_rite(source) != rite:
                    raise ValueError("Choose a service from this rite.")
                if not spec["fields"] or not set(spec["fields"]).issubset(COPY_FIELDS):
                    raise ValueError("Select what to copy.")
            sources[cache_key] = source, meta
        source, metadata = sources[cache_key]
        metadata = dict(metadata, reviewed=True)
        errors = []
        try:
            validate_schedule(day, metadata)
        except ValueError as error:
            errors.append(str(error))
        options = resolve_observance_options(day)
        handle = None if requested or special_key(source) else spec.get("handle")
        chosen = (
            next((o for o in options if o.handle == handle), None)
            if handle
            else next(iter(options), None)
        )
        if handle and not chosen:
            errors.append(
                "That observance is unavailable. Choose an observance for this date."
            )
        title = (chosen.name or chosen.alternative_name) if chosen else None
        if rite in OFFICES:
            title = office_title(rite, chosen)
        payload = blank_service_payload(owner, rite)
        payload.update(
            service_date=day.isoformat(),
            season=resolve_season(day),
            title=title,
            observance_handle=chosen.handle if chosen else None,
            planning_metadata=metadata,
        )
        row = dict(
            index=index,
            day=day,
            options=options,
            errors=errors,
            source=source,
            meta=metadata,
            payload=payload,
            fields=spec["fields"] if mode == "copy" else list(REUSABLE),
        )
        apply_season(db, row, rules, spec.get("preset"), titles)
        try:
            configure(payload, requested, row["source"])
        except ScheduleError as error:
            errors.append(error.user_message)
        if special_key(payload):
            row["special"] = True
            chosen = next(
                (o for o in options if o.handle == payload["observance_handle"]), chosen
            )
        if rite in OFFICES:
            row["office"] = True
            review_office(row)
            rows.append(row)
            continue
        row["texts"] = liturgy(row, catalogue, chosen)
        row["exception"] = bool(
            errors
            or len(options) != 1
            or row.get("rules")
            or day.weekday() != 6
            or any(not t[1] or t[2] for t in row["texts"])
        )
        rows.append(row)
    return rows


def check_existing(db, owner, batch, rows):
    start, end = min(r["day"] for r in rows), max(r["day"] for r in rows)
    by_day = {}
    for saved in db.fetch_all(
        """select id,service_date,creation_token,rite,
        json_extract(service_option_values,'$."special.rite"') as special,
        json_extract(planning_metadata,'$.zone') as zone,
        json_extract(planning_metadata,'$.fold') as fold,
        json_extract(planning_metadata,'$.time') as clock,
        json_extract(planning_metadata,'$.location') as location
        from services where user_id=? and service_date between ? and ? order by id""",
        (owner, start.isoformat(), end.isoformat()),
    ):
        if (saved["creation_token"] or "").startswith(f"{owner}:{batch}:"):
            continue
        by_day.setdefault(saved["service_date"], []).append(dict(saved))
    for row in rows:
        meta = row["meta"]
        slot = dict(
            special=special_key(row["payload"]),
            rite=row["payload"]["rite"],
            clock=meta["time"],
            zone=meta["zone"],
            location=meta["location"],
            fold=meta.get("fold"),
        )
        entries = by_day.setdefault(row["day"].isoformat(), [])
        row["existing"] = [
            item
            for item in entries
            if (item["rite"] or DEFAULT_RITE) == slot["rite"]
            and item["special"] == slot["special"]
            and all(
                item[key] in (None, "")
                or slot[key] in (None, "")
                or item[key] == slot[key]
                for key in ("clock", "zone", "location", "fold")
            )
        ]
        if row["existing"]:
            row["exception"] = True
        entries.append(dict(slot, id=None))


def schedule_portion(schedule):
    # Keep all of a day's services together, with at most 100 rows per review.
    slots = schedule["slots"]
    limit = 100 // len(slots)
    dates = schedule["days"]
    specs = [
        dict(slot, day=day, mode="template" if slot["template_id"] else "defaults")
        for day in dates[:limit]
        for slot in slots
    ]
    return specs, dict(schedule, days=dates[limit:])


def review(specs=None, *, schedule=None, continuation_id=None):
    db = get_database_gateway()
    owner = g.user["id"]
    # Do not carry actions or edits from the previous portion into the next.
    form = {} if schedule else request.form
    if schedule:
        specs, schedule = schedule_portion(schedule)
    signer = URLSafeTimedSerializer(current_app.secret_key, salt="service-date-review")
    ticket = form.get("ticket") if specs is None else None
    previous = None
    batch = continuation_id or uuid.uuid4().hex
    if ticket:
        account, batch, previous, original, *extra = signer.loads(ticket, max_age=7200)
        schedule = extra[0] if extra else None
        if schedule and form.get("quick"):
            raise BadSignature("Schedules require review")
        if owner != account:
            raise BadSignature("Wrong planner")
        if not form.get("quick"):
            specs = original
            for i, spec in enumerate(specs):
                for key in ("handle", "time", "zone", "location", "fold", "preset"):
                    name = f"{key}_{i}"
                    if name in form:
                        spec[key] = form[name]
                if form.get(f"accept_{i}") == "1":
                    spec["handle"] = ""
                if spec.get("mode") == "copy" and form.get(f"omit_{i}"):
                    spec["fields"] = [
                        k for k in spec["fields"] if k != "proper_overrides"
                    ]
                    if not spec["fields"]:
                        # This signed row started as a valid copy. With nothing
                        # left to copy, use the same defaults as a fresh service.
                        spec["mode"] = "defaults"
                        spec.pop("from_service_id", None)
    if specs is None:
        specs = initial_specs(form)
    rows = resolve_rows(db, owner, specs)
    check_existing(db, owner, batch, rows)
    revision = fingerprint(rows)
    token = signer.dumps([owner, batch, revision, specs, schedule])
    quick = len(rows) == 1 and not rows[0]["exception"]
    if form.get("inline"):
        return render_template(
            "_date_summary.html", row=rows[0], ticket=token if quick else None
        )
    for row in rows:
        action = form.get(f"action_{row['index']}")
        row["skip"] = action == "skip" or (
            bool(row["existing"]) and action != "another"
        )
        if (
            not row["options"]
            and not row.get("office")
            and not row.get("fixed_readings")
        ):
            row["accepted"] = form.get(f"accept_{row['index']}") == "1"
            if not row["accepted"]:
                row["errors"].append(
                    "Confirm this date without an appointed observance or skip it."
                )
        if "occurs twice" in " ".join(row["errors"]) or "fold" in row["meta"]:
            from .planning_time import offset_for

            try:
                row["offsets"] = [
                    f"UTC{-offset_for(row['day'],dict(row['meta'],fold=n))/60:+g}"
                    for n in (0, 1)
                ]
            except (ValueError, TypeError):
                row["offsets"] = ["", ""]
        row["payload"]["creation_token"] = f"{owner}:{batch}:{row['index']}"
    if previous or continuation_id:
        for done in db.fetch_all(
            "select id,creation_token from services where user_id=? and creation_token like ?",
            (owner, f"{owner}:{batch}:%"),
        ):
            for row in rows:
                if done["creation_token"] == row["payload"]["creation_token"]:
                    row["done"] = done["id"]
    pending = [r for r in rows if not r.get("done") and not r["skip"]]
    message = None
    if previous and previous != revision:
        message = (
            "The choices changed. Check the refreshed dates before creating services."
        )
    elif (
        previous
        and (form.get("confirm") or (quick and form.get("quick")))
        and not any(r["errors"] for r in pending)
    ):
        for row in pending:
            try:
                if row["source"]:
                    row["done"] = create_service_from_copy(
                        db, owner, row["source"], row["payload"], row["fields"]
                    )
                else:
                    row["done"] = create_service(db, row["payload"])
            except Exception:
                current_app.logger.exception("Interrupted service creation")
                row["errors"].append(
                    "Creation unconfirmed. Refresh to check what was saved before retrying."
                )
                message = "Creation interrupted. Later dates have not been attempted."
                break
        else:
            if schedule and schedule["days"]:
                # Retries of the same confirmation must reach the same next batch.
                flash(
                    f"{sum(bool(r.get('done')) for r in rows)} services created in this group."
                )
                return review(
                    schedule=dict(schedule, number=schedule["number"] + 1),
                    continuation_id=fingerprint(batch)[:32],
                )
            if len(rows) == 1 and rows[0].get("done"):
                return redirect(url_for("main.service", service_id=rows[0]["done"]))
            flash(f"{sum(bool(r.get('done')) for r in rows)} services created.")
            return redirect(url_for("main.services"))
    return render_template(
        "date_review.html",
        rows=rows,
        ticket=token,
        schedule=schedule,
        message=message,
        count=sum(not r.get("done") for r in pending),
    )


def register_date_review(bp):
    @bp.post("/services/review-dates")
    @login_required
    def review_dates():
        try:
            return review()
        except BadSignature:
            return render_error("This review expired. Start again from Services.", 400)
        except ValueError as error:
            return render_error(str(error), 400)
