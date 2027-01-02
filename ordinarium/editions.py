"""Resolve one reviewed service for a particular audience and destination."""

import json
from .document_editions import filter_edition
from .db import get_database_gateway
from .plan_items import build_plan_items
from .plan_tokens import parse_json_object, parse_plan_tokens
from .planning_time import read_metadata
from .reading_choices import selections
from .scripture import FULL_TEXT, resolve_passage
from .service_review import check_service, digest
from .service_store import load_service_for_text
from .text_rendering import build_rendered_ordinaries


def resolve_edition(
    service_id,
    owner,
    destination="share",
    version=None,
    *,
    audience="celebrant",
    selected=None,
    layout=None
):
    """Use named inputs in memory, never restore one into the owner's draft."""
    current, data = load_service_for_text(service_id, owner)
    if not current:
        return None
    saved = dict(current)
    prepared = None
    label = "Current service"
    if version is not None:
        named = get_database_gateway().fetch_one(
            """select snapshot,label from service_history where user_id=? and service_id=?
            and id=? and kind='named'""",
            (owner, service_id, version),
        )
        if not named:
            return None
        label = named["label"]
        snapshot = json.loads(named["snapshot"])
        for key in (
            "title",
            "service_date",
            "season",
            "observance_handle",
            "rite",
            "text_order",
            "text_disabled",
            "planning_metadata",
        ):
            saved[key] = snapshot.get(key)
        for key in ("service_option_values", "lesson_overrides", "proper_overrides"):
            data[key] = parse_json_object(snapshot.get(key))
        data["observance_handle"] = saved["observance_handle"]
        data["offertory_sentence_id"] = snapshot.get("offertory_sentence_id")
        prepared = build_plan_items(
            service_id,
            saved["rite"],
            parse_plan_tokens(saved["text_order"]),
            parse_plan_tokens(saved["text_disabled"]),
            user_id=owner,
            options=data["service_option_values"],
            custom_rows=snapshot.get("custom", []),
        )
    context = build_rendered_ordinaries(
        service_id,
        saved,
        data,
        user_id=owner,
        include_metadata=True,
        document_details=audience != "celebrant",
        stable_choices=True,
        prepared_items=prepared,
        reading_destination=destination,
        link_lesson_references=destination == "share",
    )
    if not context:
        return None
    originals = context["ordinaries"]
    context, choices, included = filter_edition(context, audience, selected)
    if owner < 0 and audience in ("bulletin", "musician"):
        # Include only surviving anchors before stamping, previewing or freezing
        # the edition. Re-opening a fixed edition bypasses this resolver.
        from .team_music import with_music

        anchors = [dict(key=r["token"], disabled=False) for r in originals]
        context = with_music(dict(id=service_id), anchors, context, audience)
    tokens = {row["token"] for row in context["ordinaries"]}
    # Review each selected row before reducing it to a heading or music cue.
    review_rows = [row for row in originals if row["token"] in tokens]
    if audience != "celebrant":
        # A reader who selected just one lesson should review only that reading.
        lessons = data["lesson_overrides"]
        data = dict(
            data,
            lesson_overrides={
                **{key: value for key, value in lessons.items() if key in included},
                "_readings": {
                    key: value
                    for key, value in selections(lessons).items()
                    if key in included
                },
            },
        )
    review = check_service(
        service_id,
        owner,
        destination,
        (saved, data),
        resolved_rows=review_rows,
    )
    # This clock belongs to the reader, not the content fingerprint.
    generated = context.pop("generated_at_display", None)
    # Rendered wording already includes the options. Exclude unused private text.
    context.pop("service_option_values", None)
    sources = []
    for key, choice in selections(data["lesson_overrides"]).items():
        if audience != "celebrant" and key not in included:
            continue
        if not isinstance(choice, dict) or choice.get("mode") == "omit":
            continue
        source, citation = choice.get("source"), choice.get("citation")
        if not isinstance(source, str) or not isinstance(citation, str):
            continue
        full = choice.get("display") == "full" and bool(
            resolve_passage(citation, source, "full", destination).text
        )
        if audience in {"order", "musician"}:
            full = False
        sources.append(
            dict(
                key=key,
                source=source,
                citation=citation,
                display="full" if full else "reference",
            )
        )
    edition = dict(
        format=1,
        context=context,
        sources=sources,
        day=saved["service_date"],
        zone=read_metadata(saved["planning_metadata"]).get("zone"),
        label=label,
        revision=current["revision"],
        audience=audience,
        layout=layout or {},
    )
    edition["stamp"] = digest([review["stamp"], version, edition])
    from . import pastoral

    options = data["service_option_values"]
    slug = options.get("special.rite")
    if slug in pastoral.TITLES and options.get(pastoral.DISPLAY) == "show":
        edition["included_names"] = [
            name
            for name in pastoral.included_names(slug, options).values()
            if any(name in row["text"] for row in context["ordinaries"])
        ]
    edition["generated_at_display"] = generated
    edition["choices"] = choices
    for key in ("issues", "pending", "blocked"):
        edition[key] = review[key]
    if not context["ordinaries"] and audience != "celebrant":
        edition["blocked"] = True
        # Preserve the existing empty-liturgy block's fingerprint on resubmit.
        for finding in edition["pending"]:
            if finding["kind"] == "block" and finding["key"] == "date":
                finding["message"] = "Select at least one section to include."
    return edition


def frozen_payload(edition):
    """No review messages, creator identity, source version names or schedule details."""
    return {
        key: edition[key]
        for key in ("format", "context", "sources", "day", "zone", "audience", "layout")
    }


def owner_fixed_edition(service_id, owner, edition_id, destination):
    row = get_database_gateway().fetch_one(
        """select e.payload,e.created_at from service_editions e
        join services s on s.id=e.service_id where e.service_id=? and s.user_id=? and e.id=?""",
        (service_id, owner, edition_id),
    )
    if not row:
        return None
    edition = json.loads(row["payload"])
    if edition.get("format") != 1 or any(
        item["display"] == "full"
        and destination not in FULL_TEXT.get(item["source"], ())
        for item in edition["sources"]
    ):
        return None
    edition["created_at"] = row["created_at"]
    return edition
