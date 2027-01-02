"""Search a bounded page of a planner's services, resolving live choices on read."""

import hashlib
import html
import json
import re
from datetime import date

from flask import abort, g, jsonify, request, url_for

from .auth_session import login_required
from .db import get_database_gateway
from .plan_lessons import _lookup_lesson_biblia_book_code, _parse_lesson_reference_text
from .service_store import load_service_for_text
from .text_overrides import load_user_text_overrides
from .text_rendering import build_rendered_ordinaries

PAGE_SIZE = 4
LESSONS = {
    "The Lessons (1)": "lesson_1_reference",
    "The Lessons (2)": "lesson_2_reference",
    "The Lessons (Gospel)": "gospel_reference",
    "The Lessons (Psalter)": "psalm_reference",
}
PROPERS = {
    "The Collect of the Day": "collect_of_the_day",
    "The Sursum Corda": "proper_preface",
    "The Offertory": "offertory_sentence",
}


def _plain(text):
    return " ".join(html.unescape(re.sub(r"<[^>]+>|[*_#]", "", text)).split())


def _citation(text):
    if len(text) > 200:
        return None
    text = re.sub(r"(?<=\d)\.(?=\d)", ":", text)
    book, verses = _parse_lesson_reference_text(text.replace(".", " ").strip())
    if not book:
        return None
    aliases = {
        "jn": "john",
        "mt": "matthew",
        "mk": "mark",
        "lk": "luke",
        "psalms": "psalm",
    }
    name = aliases.get(book.casefold(), book)
    code = _lookup_lesson_biblia_book_code(name) or name.casefold()
    return code, verses.replace("–", "-").replace(" ", "").casefold()


def _excerpt(text, query, citation):
    body = _plain(text)
    index = body.casefold().find(query.casefold())
    if citation and (search := _citation(query)):
        ref = _citation(citation)
        if ref:
            # Resolve references before plain substring matches. John 3:1
            # is neither John 3:16 nor 1 John 3:1, even with full book names.
            if ref[0] != search[0] or not ref[1].startswith(search[1]):
                return None
            suffix = ref[1][len(search[1]) :]
            return citation if not suffix or suffix[0] in ":,-" else None
    if index < 0:
        return None
    start = max(0, index - 55)
    end = index + len(query) + 110
    return ("…" if start else "") + body[start:end] + ("…" if end < len(body) else "")


def _choices(owner, source, overrides):
    saved, data = load_service_for_text(source["id"], owner)
    if not saved:
        return
    from .offices import OFFICES

    parts = {}
    rows = build_rendered_ordinaries(
        source["id"],
        saved,
        data,
        user_id=owner,
        link_lesson_references=False,
        reading_destination="search",
        document_details=saved["rite"] in OFFICES,
        overrides_by_text_id=overrides,
        stable_choices=True,
        selected_fragments=parts,
    )
    for row in rows or ():
        title = row["detailed_title"] or row["title"]
        text = row["text"]
        if not text:
            continue
        kind, value = "custom" if row["type"] == "custom" else "prayer", None
        if kind != "custom":
            if reading := row.get("document_reading"):
                kind, value = "reading", reading["reference"]
                if reading["key"] == "psalm" and not value.lower().startswith("ps"):
                    value = "Psalm " + value
                text = value
            elif title in LESSONS:
                kind, value = "reading", parts.get(LESSONS[title])
            elif row["title"] in PROPERS:
                kind = PROPERS[row["title"]]
                part = parts.get(kind)
                if part:
                    value = part["id"]
        # Raw custom Markdown retains credits. Flatten HTML fragments from
        # generated prayers before entering them in a user-authored field.
        content = (
            text if kind == "custom" else html.unescape(re.sub(r"<[^>]+>", "", text))
        )
        fingerprint = hashlib.sha256(
            json.dumps([title, content, kind, value]).encode()
        ).hexdigest()
        yield dict(
            service_id=source["id"],
            date=source["service_date"],
            rite=source["rite"],
            source=source["title"] or "Untitled service",
            token=row["token"],
            title=title,
            kind=kind,
            value=value,
            text=content,
            fingerprint=fingerprint,
            url=url_for("main.service_view", service_id=source["id"]),
        )


def _page(db, owner, mode, offset):
    params = [owner]
    where = "s.user_id=?"
    order = "s.updated_at desc"
    if mode == "past":
        where += " and s.service_date < ?"
        params.append(date.today().isoformat())
        order = "s.service_date desc"
    elif mode == "favorites":
        where += """ and exists (select 1 from planning_library l where l.user_id=s.user_id
          and l.kind='text_favorite' and json_extract(l.data,'$.service_id')=s.id)"""
    return db.fetch_all(
        f"""select s.id,s.title,s.service_date,s.rite from services s
            where {where} order by {order},s.id desc limit ? offset ?""",
        (*params, PAGE_SIZE + 1, offset),
    )


def register_text_library(bp):
    @bp.get("/services/text-library")
    @login_required
    def text_library():
        mode = request.args.get("mode", "past")
        query = request.args.get("q", "").strip()
        category = request.args.get("kind", "all")
        offset = request.args.get("offset", 0, type=int)
        if (
            mode not in ("past", "recent", "favorites")
            or len(query) > 150
            or not 0 <= offset < 2**63
        ):
            abort(400)
        db = get_database_gateway()
        owner = g.user["id"]
        sources = _page(db, owner, mode, offset)
        favorites = {
            row["key"]: json.loads(row["data"])["fingerprint"]
            for row in db.fetch_all(
                "select key,data from planning_library where user_id=? and kind='text_favorite'",
                (owner,),
            )
        }
        overrides = load_user_text_overrides(owner)
        matches = []
        for source in sources[:PAGE_SIZE]:
            for item in _choices(owner, source, overrides):
                kind = item["kind"]
                if category not in ("all", kind) and not (
                    category == "custom" and kind == "prayer"
                ):
                    continue
                if category not in ("all", "custom") and not item["value"]:
                    continue
                key = f"{source['id']}:{item['token']}"
                item["favorite"] = favorites.get(key) == item["fingerprint"]
                if mode == "favorites" and not item["favorite"]:
                    continue
                excerpt = _excerpt(
                    item["title"] + " " + item["text"],
                    query,
                    item["value"] if kind == "reading" else None,
                )
                if excerpt is not None:
                    matches.append(dict(item, excerpt=excerpt))
        if category == "custom":
            matches.sort(key=lambda item: item["kind"] != "custom")
        response = jsonify(
            items=matches,
            next_offset=offset + PAGE_SIZE if len(sources) > PAGE_SIZE else None,
        )
        response.headers["Cache-Control"] = "private, no-store"
        return response

    @bp.post("/services/text-library/favorite")
    @login_required
    def text_favorite():
        db = get_database_gateway()
        owner = g.user["id"]
        service_id = request.form.get("service_id", type=int)
        token = request.form.get("token")
        if not service_id or not 0 < service_id < 2**63 or not token:
            abort(400)
        source = db.fetch_one(
            "select id,title,rite,service_date from services where user_id=? and id=?",
            (owner, service_id),
        )
        if not source:
            abort(404)
        item = next(
            (
                x
                for x in _choices(owner, source, load_user_text_overrides(owner))
                if x["token"] == token
            ),
            None,
        )
        if not item or item["fingerprint"] != request.form.get("fingerprint"):
            return (
                jsonify(
                    error="The source has changed. Refresh the results before continuing."
                ),
                409,
            )
        key = f"{service_id}:{token}"
        selected = request.form.get("favorite") == "1"
        if selected:
            db.execute(
                """insert into planning_library(user_id,kind,key,data) values (?,'text_favorite',?,?)
                on conflict(user_id,kind,key) do update set data=excluded.data""",
                (
                    owner,
                    key,
                    json.dumps(
                        {"service_id": service_id, "fingerprint": item["fingerprint"]}
                    ),
                ),
            )
        else:
            db.execute(
                "delete from planning_library where user_id=? and kind='text_favorite' and key=?",
                (owner, key),
            )
        return jsonify(favorite=selected)
