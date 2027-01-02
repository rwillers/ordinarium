"""One on-demand, owner-only preview of an appointed passage. Never save the text."""

import re
from urllib.parse import quote

from flask import current_app, g, jsonify, request, render_template
from .plan_access import plan_owner
from .auth_session import login_required
from .db import get_database_gateway
from .plan_lessons import _parse_lesson_reference_text
from .reading_choices import available_choices
from .scripture import fetch_esv_preview
from .scripture_activation import web_retired, confirm_preview
from .service_store import load_service_payload


# Canonical numbering only, no verse text. Whole Psalms must be complete.
# fmt: off
PSALM_LENGTHS = (
    6, 12, 8, 8, 12, 10, 17, 9, 20, 18,
    7, 8, 6, 7, 5, 11, 15, 50, 14, 9,
    13, 31, 6, 10, 22, 12, 14, 9, 11, 12,
    24, 11, 22, 22, 28, 12, 40, 22, 13, 17,
    13, 11, 5, 26, 17, 11, 9, 14, 20, 23,
    19, 9, 6, 7, 23, 13, 11, 11, 17, 12,
    8, 12, 11, 10, 13, 20, 7, 35, 36, 5,
    24, 20, 28, 23, 10, 12, 20, 72, 13, 19,
    16, 8, 18, 12, 13, 17, 7, 18, 52, 17,
    16, 15, 5, 23, 11, 13, 12, 9, 9, 5,
    8, 28, 22, 35, 45, 48, 43, 13, 31, 7,
    10, 10, 9, 8, 18, 19, 2, 29, 176, 7,
    8, 9, 4, 8, 5, 6, 5, 6, 8, 8,
    3, 18, 3, 3, 21, 26, 9, 8, 24, 13,
    10, 7, 12, 15, 21, 10, 20, 14, 9, 6,
)
# fmt: on
# A single chapter at most. For the remaining allowlisted books 40 verses
# is strictly less than half the book. Reject unsupported books by default.
BOOKS = set(
    "Acts Amos Colossians Daniel Deuteronomy Ecclesiastes Ephesians Exodus Ezekiel Galatians Genesis Habakkuk Hebrews Hosea Isaiah James Jeremiah Job Joel John Jonah Joshua Judges Lamentations Leviticus Luke Malachi Mark Matthew Micah Nehemiah Numbers Philippians Proverbs Psalm Revelation Romans Ruth Titus Zechariah Zephaniah".split()
)
BOOKS.update(
    {
        "1 Corinthians",
        "2 Corinthians",
        "1 John",
        "1 Kings",
        "2 Kings",
        "1 Peter",
        "2 Peter",
        "1 Samuel",
        "2 Samuel",
        "1 Thessalonians",
        "2 Thessalonians",
        "1 Timothy",
        "2 Timothy",
        "2 Chronicles",
    }
)
LARGE_BOOKS = set(
    "Acts Deuteronomy Exodus Genesis Isaiah Jeremiah John Joshua Leviticus Luke Mark Matthew Numbers Proverbs Psalm".split()
)
SHORT_BOOKS = {
    "Habakkuk": 56,
    "Joel": 73,
    "Jonah": 48,
    "Malachi": 55,
    "Titus": 46,
    "Zephaniah": 53,
    "2 Peter": 61,
    "2 Thessalonians": 47,
}


def appointment(citation):
    book, verses = _parse_lesson_reference_text(citation)
    book = re.sub(r"^(I{1,3}) ", lambda m: str(len(m[1])) + " ", book or "")
    if book not in BOOKS:
        return None
    if book == "Psalm" and re.fullmatch(r"[1-9]\d{0,2}", verses) and int(verses) <= 150:
        query = f"Psalm {verses}"
        return query, query, range(1, PSALM_LENGTHS[int(verses) - 1] + 1)
    match = re.fullmatch(
        r"([1-9]\d{0,2}):([1-9]\d{0,2})(?:[-–]([1-9]\d{0,2}))?", verses
    )
    if not match:
        return None
    chapter, first, last = match.groups()
    start, end = int(first), int(last or first)
    # Conservative lower bounds for large books permit every single-chapter range.
    bound = SHORT_BOOKS.get(book, 81)
    if book in LARGE_BOOKS:
        bound = 401
    if not 1 <= end - start + 1 <= min(500, (bound - 1) // 2):
        return None
    query = f"{book} {chapter}:{start}" + (f"-{end}" if end > start else "")
    return query, query, range(start, end + 1)


def register_esv(bp):
    bp.add_app_template_global(web_retired)

    @bp.get("/copyright")
    def copyright_notice():
        return render_template("copyright.html")

    @bp.post("/service/<int:service_id>/esv-preview")
    @login_required
    def esv_preview(service_id):
        def reply(status, **values):
            return (
                jsonify(**values),
                status,
                {
                    "Cache-Control": "private, no-store",
                    "X-Content-Type-Options": "nosniff",
                },
            )

        if not current_app.config["ESV_PREVIEWS_ENABLED"]:
            return reply(404)
        saved = load_service_payload(
            get_database_gateway(), service_id, plan_owner(service_id)
        )
        if not saved:
            return reply(404)
        args = request.form
        if set(args) != {"lesson_key", "appointment_id", "portion"} or args[
            "portion"
        ] not in {"long", "short"}:
            return reply(400)
        from .offices import OFFICES, preview_choices
        from datetime import date

        if saved["rite"] in OFFICES:
            if not saved["service_date"]:
                return reply(400)
            options = preview_choices(
                saved["rite"],
                date.fromisoformat(saved["service_date"]),
                saved.get("service_option_values") or {},
                saved["observance_handle"],
            )
        else:
            options = available_choices(
                saved["service_date"], saved["observance_handle"]
            )
        item = next(
            (
                option
                for option in options.get(args["lesson_key"], [])
                if str(option["id"]) == args["appointment_id"]
            ),
            None,
        )
        if not item or not (citation := item[args["portion"]]):
            return reply(400)
        passage = appointment(citation)
        if not passage:
            return reply(422)
        query = passage[0]
        body = fetch_esv_preview(item["id"], {item["id"]: passage}, "worker-managed")
        url = "https://www.esv.org/" + quote(query, safe="") + "/"
        if not body:
            return reply(503, url=url)
        confirm_preview()
        return reply(200, text=body, url=url, reference=query, webRetired=web_retired())
