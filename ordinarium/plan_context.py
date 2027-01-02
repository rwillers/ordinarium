from .triduum import links
from . import pastoral, special
from .special import fields as special_fields
from .reading_choices import available_choices, extra_readings, selections, LABELS
from datetime import date

from .db import get_database_gateway
from .plan_customizations import load_custom_templates
from .order1662_text import EXHORTATION_TOKEN, apply_order_text
from .plan_items import build_plan_items
from .plan_lessons import (
    _resolve_lesson_reference_alternates,
    _resolve_lesson_references,
)
from .plan_offertory import (
    _format_offertory_label,
    _load_offertory_sentences,
    _offertory_default_row,
)
from .plan_propers import _load_collect_options, _load_proper_preface_options
from .service_rubric_hints import resolve_service_rubric_hints, rubric_guidance
from .service_option_registry import get_service_option_definitions_for_rite
from .plan_tokens import parse_plan_tokens, parse_json_object


def build_plan_context(
    service_id,
    rite,
    user_id,
    offertory_default_prefix,
):
    db = get_database_gateway()
    saved_plan = db.fetch_one(
        """
        select
          text_order,
          text_disabled,
          title,
          season,
          service_date,
          rite,
          observance_handle,
          lesson_overrides,
          offertory_sentence_id,
          proper_overrides,
          service_option_values,
          updated_at
        from services
        where id=? and user_id=? limit 1
        """,
        (service_id, user_id),
    )
    effective_rite = saved_plan["rite"] if saved_plan and saved_plan["rite"] else rite
    rite_slug = effective_rite.replace(" ", "_").lower()
    order_tokens = parse_plan_tokens(saved_plan["text_order"]) if saved_plan else []
    disabled_tokens = (
        parse_plan_tokens(saved_plan["text_disabled"]) if saved_plan else []
    )
    ordinaries = build_plan_items(
        service_id,
        effective_rite,
        order_tokens,
        disabled_tokens,
        options=(
            parse_json_object(saved_plan["service_option_values"]) if saved_plan else {}
        ),
        user_id=user_id,
    )
    service_option_values = parse_json_object(
        saved_plan["service_option_values"] if saved_plan else None
    )
    if effective_rite == "Anglican Standard Text" and EXHORTATION_TOKEN in order_tokens:
        apply_order_text(ordinaries, service_option_values, planning=True)
    for item in ordinaries:
        item["guidance"] = rubric_guidance(item)
    observance_title = saved_plan["title"] if saved_plan and saved_plan["title"] else ""
    observance_handle = saved_plan["observance_handle"] if saved_plan else None
    lesson_defaults = {}
    lesson_alternate_options = {}
    if saved_plan and saved_plan["service_date"]:
        try:
            service_date = date.fromisoformat(saved_plan["service_date"])
        except ValueError:
            service_date = None
        if service_date:
            lesson_defaults = _resolve_lesson_references(
                saved_plan["service_date"], observance_handle
            )
            lesson_alternate_options = _resolve_lesson_reference_alternates(
                saved_plan["service_date"], observance_handle
            )
            observance_title = observance_title or ""

    service_data = {
        "season": saved_plan["season"] if saved_plan else "",
        "service_date": saved_plan["service_date"] if saved_plan else "",
        "rite": effective_rite,
        "title": saved_plan["title"] if saved_plan else "",
        "observance_handle": observance_handle or "",
        "updated_at": saved_plan["updated_at"] if saved_plan else "",
    }
    lesson_overrides = parse_json_object(
        saved_plan["lesson_overrides"] if saved_plan else None
    )
    proper_overrides = parse_json_object(
        saved_plan["proper_overrides"] if saved_plan else None
    )
    service_data["service_option_values"] = service_option_values
    rubric_hints = resolve_service_rubric_hints(observance_handle)
    service_option_definitions = get_service_option_definitions_for_rite(
        effective_rite, service_option_values
    )
    proper_collect_options = _load_collect_options(db)
    proper_preface_options = _load_proper_preface_options(db)
    proper_collect_ids = {option["id"] for option in proper_collect_options}
    proper_preface_ids = {option["id"] for option in proper_preface_options}
    raw_collect_override_id = proper_overrides.get("collect_of_the_day")
    raw_preface_override_id = proper_overrides.get("proper_preface")
    try:
        selected_collect_override_id = int(raw_collect_override_id)
    except (TypeError, ValueError):
        selected_collect_override_id = None
    if selected_collect_override_id not in proper_collect_ids:
        selected_collect_override_id = None
    try:
        selected_preface_override_id = int(raw_preface_override_id)
    except (TypeError, ValueError):
        selected_preface_override_id = None
    if selected_preface_override_id not in proper_preface_ids:
        selected_preface_override_id = None
    offertory_sentences = _load_offertory_sentences(db, offertory_default_prefix)
    offertory_default = _offertory_default_row(db, offertory_default_prefix)
    offertory_default_label = ""
    if offertory_default:
        offertory_default_label = _format_offertory_label(offertory_default["text"])
    elif offertory_sentences:
        offertory_default_label = offertory_sentences[0]["label"]
    offertory_ids = {sentence["id"] for sentence in offertory_sentences}
    raw_offertory_id = saved_plan["offertory_sentence_id"] if saved_plan else None
    selected_offertory_id = None
    if raw_offertory_id is not None:
        try:
            parsed_id = int(raw_offertory_id)
        except (TypeError, ValueError):
            parsed_id = None
        if parsed_id in offertory_ids:
            selected_offertory_id = parsed_id
    from .offices import OFFICES, preview_choices, readings

    office_groups = []
    if effective_rite in OFFICES:
        from .office_plan import groups, add_suggestions
        from .office_rendering import resolve_items

        office_groups = groups(service_option_definitions)
        ordinaries = resolve_items(
            ordinaries, service_data, service_option_values, "owner", planning=True
        )
        rubric_hints = {}
        appointments = {}
        lesson_defaults = {}
        lesson_alternate_options = {}
        if service_data["service_date"]:
            add_suggestions(
                service_option_definitions,
                effective_rite,
                service_date,
                service_option_values,
            )
            appointments = preview_choices(
                effective_rite, service_date, service_option_values, observance_handle
            )
            try:
                lesson_defaults = readings(
                    effective_rite,
                    service_date,
                    service_option_values,
                    observance_handle,
                )
            except ValueError:
                pass
    else:
        appointments = available_choices(
            service_data["service_date"], observance_handle
        )
    vigil_lessons = []
    if service_option_values.get("special.rite") == "vigil":
        from .vigil_lessons import LESSONS

        vigil_lessons = LESSONS
        appointments = {}
    if service_option_values.get("special.rite") in (
        "burial",
        "marriage",
        "palm",
        "friday",
        "saturday",
        "vigil",
    ):
        from .passion import appointments as passion_appointments

        refs, _ = passion_appointments(
            service_option_values, service_data["service_date"]
        )
        lesson_defaults.update(refs)
    slug = service_option_values.get("special.rite")
    pastoral_groups = []
    if slug in pastoral.TITLES:
        pastoral_groups = [
            *special.module(slug).GROUPS,
            ("Participants", list(pastoral.fields(slug))),
        ]
    chosen = selections(lesson_overrides)
    return {
        "pastoral_groups": pastoral_groups,
        "vigil_lessons": vigil_lessons,
        "office_groups": office_groups,
        "triduum_links": links(
            db, user_id, service_id, service_data["service_date"], service_option_values
        ),
        "special_fields": list(special_fields(service_option_values)),
        "reading_choices": appointments,
        "reading_labels": LABELS,
        "reading_selections": chosen,
        "extra_readings": extra_readings(appointments, chosen),
        "rite": effective_rite,
        "rite_slug": rite_slug,
        "ordinaries": ordinaries,
        "service_id": service_id,
        "service": service_data,
        "observance_title": observance_title,
        "rubric_hints": rubric_hints,
        "can_share": bool(saved_plan and saved_plan["service_date"]),
        "custom_templates": load_custom_templates(user_id),
        "lesson_overrides": lesson_overrides,
        "lesson_defaults": lesson_defaults,
        "lesson_alternate_options": lesson_alternate_options,
        "proper_overrides": proper_overrides,
        "service_option_values": service_option_values,
        "service_option_definitions": service_option_definitions,
        "proper_collect_options": proper_collect_options,
        "proper_preface_options": proper_preface_options,
        "collect_override_id": selected_collect_override_id,
        "proper_preface_override_id": selected_preface_override_id,
        "offertory_sentences": offertory_sentences,
        "offertory_sentence_id": selected_offertory_id,
        "offertory_default_label": offertory_default_label,
    }
