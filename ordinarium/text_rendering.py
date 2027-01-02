import json
import re
from datetime import date, datetime

from flask import current_app, render_template, request

from .order1662_text import EXHORTATION_TOKEN, apply_order_text
from .placements import placement_title, role_for, source_token, title_for_rite
from .worship import prepare_reader
from .reading_rendering import resolve_readings, with_reading_text, add_extra_readings
from .db import get_database_gateway
from .error_pages import render_error
from .liturgical_calendar import resolve_observance
from .service_option_rendering import (
    apply_greeting_response_preference,
    apply_service_option_overrides,
)
from .service_defaults import OFFERTORY_DEFAULT_PREFIX
from .service_planning import (
    build_plan_items,
    parse_plan_tokens,
    _build_lesson_readings,
    _format_lesson_reference,
    format_lesson_reference_with_biblia,
    _resolve_offertory_sentence,
    _resolve_proper_override,
)
from .user_settings import (
    resolve_default_bible_translation,
    resolve_greeting_response_form,
)
from .text_overrides import (
    house_use_slot_keys,
    load_user_text_overrides,
    mark_house_use_text,
    render_house_use_slots,
    resolve_text_override,
)

RAT_RITE = "Renewed Ancient Text"
AST_RITE = "Anglican Standard Text"
_CROSS_RITE_TITLES = (
    "The Prayers of the People",
    "The Post Communion Prayer",
    "The Confession and Absolution of Sin",
    "The Ministration of Communion",
)
_OPTION_VARIANT_HANDLES = (
    "creed.apostles",
    "creed.athanasian",
    "confession.morning_prayer",
)


def _other_rite_name(rite_name):
    if rite_name == RAT_RITE:
        return AST_RITE
    if rite_name == AST_RITE:
        return RAT_RITE
    return None


def _resolve_swap_row(row, overrides_by_text_id):
    if not row:
        return row
    resolved = resolve_text_override(row, overrides_by_text_id)
    if resolved.get("house_use_applied"):
        resolved["text"] = mark_house_use_text(resolved.get("text"))
    return resolved


def _load_cross_rite_swap_texts(db, rite_name, overrides_by_text_id):
    other_rite = _other_rite_name(rite_name)
    if not other_rite:
        return {}
    placeholders = ",".join("?" for _ in _CROSS_RITE_TITLES)
    rows = db.fetch_all(
        f"""
        select id, type, title, detailed_title, default_order, text
        from texts
        where type=?
          and filter_type=?
          and filter_content=?
          and title in ({placeholders})
        """,
        ("ordinarium", "rite", other_rite, *_CROSS_RITE_TITLES),
    )
    return {row["title"]: _resolve_swap_row(row, overrides_by_text_id) for row in rows}


def _load_option_variant_texts(db, overrides_by_text_id):
    placeholders = ",".join("?" for _ in _OPTION_VARIANT_HANDLES)
    rows = db.fetch_all(
        f"""
        select id, type, filter_content, title, detailed_title, default_order, text
        from texts
        where type=?
          and filter_type=?
          and filter_content in ({placeholders})
        """,
        ("ordinarium", "handle", *_OPTION_VARIANT_HANDLES),
    )
    return {
        row["filter_content"]: _resolve_swap_row(row, overrides_by_text_id)
        for row in rows
    }


def _apply_selected_canonical_text(output, selected, include_title=False):
    if not selected:
        return
    output["text"] = selected["text"]
    if include_title:
        output["title"] = selected["title"]
        output["detailed_title"] = selected["title"]
    if selected.get("house_use_applied"):
        output["house_use_applied"] = True
        output["house_use_stale"] = bool(selected.get("house_use_stale"))
        output["house_use_slots"] = selected.get("house_use_slots") or ()


def _apply_service_option_text_swaps(
    ordinaries,
    rite_name,
    service_option_values,
    swap_texts,
    option_variant_texts,
):
    if not isinstance(ordinaries, list) or not ordinaries:
        return ordinaries
    if not isinstance(service_option_values, dict):
        return ordinaries

    prayers_form = service_option_values.get("prayers.form")
    target_prayers_rite = None
    if prayers_form == "rat":
        target_prayers_rite = RAT_RITE
    elif prayers_form == "ast":
        target_prayers_rite = AST_RITE
    swap_prayers = bool(target_prayers_rite and target_prayers_rite != rite_name)
    swap_post_communion = (
        service_option_values.get("post_communion.form") == "other_rite"
    )
    swap_confession = service_option_values.get("confession.form") == "other_rite"
    swap_distribution_source = (
        service_option_values.get("communion.distribution.source_rite") == "other_rite"
    )
    creed_form = service_option_values.get("creed.form")
    confession_form = service_option_values.get("confession.form")

    if not any(
        (
            swap_prayers,
            swap_post_communion,
            swap_confession,
            swap_distribution_source,
            creed_form in {"apostles", "athanasian"},
            confession_form == "morning_prayer",
        )
    ):
        return ordinaries

    updated = []
    for item in ordinaries:
        output = dict(item)
        if output.get("type") == "custom" or output.get("house_use_applied"):
            updated.append(output)
            continue
        title = output.get("title") or ""
        if swap_prayers and title == "The Prayers of the People":
            swapped = swap_texts.get("The Prayers of the People")
            if swapped:
                _apply_selected_canonical_text(output, swapped)
        elif swap_post_communion and title == "The Post Communion Prayer":
            swapped = swap_texts.get("The Post Communion Prayer")
            if swapped:
                _apply_selected_canonical_text(output, swapped)
        elif title == "The Nicene Creed":
            variant_handle = {
                "apostles": "creed.apostles",
                "athanasian": "creed.athanasian",
            }.get(creed_form)
            variant = (
                option_variant_texts.get(variant_handle) if variant_handle else None
            )
            if variant:
                _apply_selected_canonical_text(output, variant, include_title=True)
        elif title == "The Confession and Absolution of Sin":
            if confession_form == "morning_prayer":
                variant = option_variant_texts.get("confession.morning_prayer")
                if variant:
                    _apply_selected_canonical_text(output, variant)
            elif swap_confession:
                swapped = swap_texts.get("The Confession and Absolution of Sin")
                if swapped:
                    _apply_selected_canonical_text(output, swapped)
        elif title == "The Ministration of Communion" and swap_distribution_source:
            swapped = swap_texts.get("The Ministration of Communion")
            if swapped:
                output["text"] = _swap_communion_distribution_formulas(
                    output.get("text") or "",
                    swapped.get("text") or "",
                )
                if swapped.get("house_use_applied"):
                    output["house_use_applied"] = True
                    output["house_use_stale"] = bool(swapped.get("house_use_stale"))
        updated.append(output)
    return updated


def _swap_communion_distribution_formulas(text, other_rite_text):
    pattern = re.compile(
        r"(?s)(.*\*The Bread and Cup are given to the communicants with these words\*\n\n)"
        r"(The Body of our Lord Jesus Christ, \[.*?\]\n\n"
        r"The Blood of our Lord Jesus Christ, \[.*?\])"
        r"(\n\n\*During the ministration of Communion,.*)"
    )
    current_match = pattern.fullmatch(text or "")
    other_match = pattern.fullmatch(other_rite_text or "")
    if not current_match or not other_match:
        return text
    return f"{current_match.group(1)}{other_match.group(2)}{current_match.group(3)}"


def _align_penitential_plan_items(plan_items):
    kyrie = next(
        (
            item
            for item in plan_items
            if item.get("type") == "text" and role_for(item.get("token")) == "kyrie"
        ),
        None,
    )
    trisagion = next(
        (
            item
            for item in plan_items
            if item.get("type") == "text" and role_for(item.get("token")) == "trisagion"
        ),
        None,
    )
    if kyrie is None or trisagion is None:
        return plan_items

    # The editor uses the Kyrie row to position and include either acclamation;
    # its hidden Trisagion row can still have a different saved position.
    aligned = []
    for item in plan_items:
        if item is trisagion:
            continue
        aligned.append(item)
        if item is kyrie:
            aligned.append({**trisagion, "disabled": kyrie.get("disabled", False)})
    return aligned


def render_text_page(service_id, saved_service, saved_data, user_id=None):
    if not saved_service:
        return render_error("Service ID required to generate text.", 400)
    if not saved_service["rite"]:
        return render_error("Service rite is required to generate text.", 400)
    rendered_service = dict(saved_service)
    season = request.args.get("season", "").strip()
    if rendered_service.get("season"):
        season = rendered_service["season"]
    elif season:
        rendered_service["season"] = season

    context = build_rendered_ordinaries(
        service_id,
        rendered_service,
        saved_data,
        user_id=user_id,
        include_metadata=True,
        reading_destination="owner" if user_id else "share",
    )
    if not context:
        return render_error("Content not found.", 404)
    if service_id and user_id:
        from flask import g

        account = g.user["id"] if user_id < 0 else user_id
        context["reader_key"] = f"{account}:{service_id}"
        context["reader_version"] = prepare_reader(context)
    return render_template(
        "text.html",
        service_id=service_id,
        allow_export=bool(user_id),
        **context,
    )


def build_rendered_ordinaries(
    service_id,
    saved_service,
    saved_data,
    user_id=None,
    include_metadata=False,
    link_lesson_references=True,
    overrides_by_text_id=None,
    stable_choices=False,
    *,
    selected_fragments=None,
    prepared_items=None,
    reading_destination="reference",
    document_details=False,
):
    if not saved_service:
        return None
    if not isinstance(saved_service, dict):
        saved_service = dict(saved_service)
    if not saved_service.get("rite"):
        return None
    db = get_database_gateway()
    owner_user_id = saved_data.get("owner_user_id") or user_id
    if overrides_by_text_id is None:
        overrides_by_text_id = (
            load_user_text_overrides(owner_user_id) if owner_user_id is not None else {}
        )
    text_cache = {}
    # A reviewed sync must render the same defaults when the worker runs.
    choice_order = (
        "order by id"
        if service_id or stable_choices or saved_service.get("reviewed")
        else "order by random()"
    )

    def resolve_canonical_row(row):
        if not row:
            return row
        resolved = resolve_text_override(row, overrides_by_text_id)
        if resolved.get("house_use_applied"):
            resolved["text"] = mark_house_use_text(resolved.get("text"))
        return resolved

    def fetch_text(text_type, filter_type, filter_content, random_choice=False):
        key = (text_type, filter_type, filter_content)
        if key in text_cache:
            return text_cache[key]
        order_clause = choice_order if random_choice else ""
        row = db.fetch_one(
            f"select id, type, title, detailed_title, default_order, text from texts where type=? and filter_type=? and filter_content=? {order_clause} limit 1",
            (text_type, filter_type, filter_content),
        )
        resolved = resolve_canonical_row(row)
        text_cache[key] = resolved
        return resolved

    def render_template_text(value, context):
        if not value:
            return ""
        template = current_app.jinja_env.from_string(value)
        return template.render(context)

    rite_name = saved_service["rite"]
    title = title_for_rite(rite_name)
    from .offices import OFFICES

    if rite_name in OFFICES:
        from .office_rendering import render_office

        items = prepared_items
        if items is None:
            items = build_plan_items(
                service_id,
                rite_name,
                parse_plan_tokens(saved_service.get("text_order")),
                parse_plan_tokens(saved_service.get("text_disabled")),
                user_id=owner_user_id,
                overrides_by_text_id=overrides_by_text_id,
            )
        return render_office(
            items,
            saved_service,
            saved_data.get("service_option_values") or {},
            reading_destination,
            include_metadata,
            document_details,
        )
    rite = fetch_text("ordinarium", "rite", rite_name)
    if not rite:
        return None

    order_tokens = parse_plan_tokens(saved_service.get("text_order"))
    disabled_tokens = parse_plan_tokens(saved_service.get("text_disabled"))
    plan_items = prepared_items
    if plan_items is None:
        plan_items = build_plan_items(
            service_id,
            rite_name,
            order_tokens,
            disabled_tokens,
            user_id=owner_user_id,
            options=saved_data.get("service_option_values"),
            overrides_by_text_id=overrides_by_text_id,
        )
    plan_items = _align_penitential_plan_items(plan_items)
    is_1662 = rite_name == AST_RITE and EXHORTATION_TOKEN in order_tokens
    options = saved_data.get("service_option_values") or {}
    special = options.get("special.rite")
    if special:
        from .special import TITLES

        from .pastoral import display_title

        title = display_title(options, TITLES[special])
    if special == "confirmation":
        options = {**options, "creed.form": "nicene"}
    if special == "vigil":
        options = {
            "dismissal.alleluia_mode": "on",
            "fraction.alleluia_mode": "auto",
            **options,
        }
    use_remainder = is_1662 and options.get("order1662.ending") == "remainder"
    if use_remainder:
        # Select the remainder instead of the alternative from the other rite.
        options = {**options, "post_communion.form": "own_rite"}
    ordinaries = [
        {
            "token": item.get("token"),
            "title": item.get("title"),
            "detailed_title": item.get("detailed_title"),
            "text": item.get("text"),
            "type": item.get("type"),
            "canonical_type": item.get("canonical_type"),
            "house_use_applied": bool(item.get("house_use_applied")),
            "house_use_stale": bool(item.get("house_use_stale")),
            "house_use_slots": item.get("house_use_slots") or (),
        }
        for item in plan_items
        if not item.get("disabled")
        or (use_remainder and item.get("token") == "text:1282")
    ]
    if not ordinaries:
        return None

    season = "Easter" if special == "vigil" else saved_service.get("season") or ""
    cross_rite_swap_texts = _load_cross_rite_swap_texts(
        db, rite_name, overrides_by_text_id
    )
    option_variant_texts = _load_option_variant_texts(db, overrides_by_text_id)
    ordinaries = _apply_service_option_text_swaps(
        ordinaries,
        rite_name,
        options,
        cross_rite_swap_texts,
        option_variant_texts,
    )
    ordinaries = apply_service_option_overrides(ordinaries, options, season=season)
    if special == "vigil":
        from .special_vigil import adapt

        for row in ordinaries:
            role = role_for(row["token"])
            if role in ("intercessions", "dismissal"):
                row["text"] = adapt(role, row["text"], options)
    if is_1662:
        apply_order_text(ordinaries, options)
        if use_remainder and "text:1282" in disabled_tokens:
            ordinaries = [row for row in ordinaries if row["token"] != "text:1282"]
            if not ordinaries:
                return None
    ordinaries = apply_greeting_response_preference(
        ordinaries,
        resolve_greeting_response_form(
            (saved_data or {}).get("greeting_response_form")
        ),
    )

    acclamation = None
    if season:
        acclamation = fetch_text("acclamation", "season", season, random_choice=True)
    if not acclamation:
        acclamation = resolve_canonical_row(
            db.fetch_one(
                f"select id, type, title, detailed_title, default_order, text from texts where type=? and ((filter_type=? and filter_content=?) or (filter_type=? and filter_content=?)) {choice_order} limit 1",
                ("acclamation", "other", "At Any Time", "day", "The Lord’s Day"),
            )
        )
    offertory_sentence = _resolve_offertory_sentence(
        db, OFFERTORY_DEFAULT_PREFIX, saved_data.get("offertory_sentence_id")
    )
    from .pastoral import preface

    occasion = preface(special, options)
    proper_preface = (
        fetch_text("proper_preface", "occasion", occasion) if occasion else None
    )
    if not proper_preface and season:
        proper_preface = fetch_text(
            "proper_preface", "season", season, random_choice=True
        )
    if not proper_preface:
        proper_preface = resolve_canonical_row(
            db.fetch_one(
                f"select id, type, title, detailed_title, default_order, text from texts where type=? and ((filter_type=? and filter_content=?) or (filter_type=? and filter_content=?)) {choice_order} limit 1",
                (
                    "proper_preface",
                    "other",
                    "At Any Time",
                    "day",
                    "The Lord’s Day",
                ),
            )
        )
    decalogue_text = fetch_text("law_form", "rite", rite_name)

    observance = None
    propers_list = []
    if saved_service and saved_service.get("service_date"):
        try:
            observance = resolve_observance(
                date.fromisoformat(saved_service["service_date"]),
                saved_data.get("observance_handle"),
            )
        except ValueError:
            observance = None
    if observance:
        propers_list = list(observance.propers)

    collect_text = None
    if propers_list:
        propers_json = json.dumps(propers_list)
        collect_text = db.fetch_one(
            "select texts.id, texts.type, texts.title, texts.detailed_title, texts.default_order, texts.text from texts join json_each(?) propers on texts.filter_content=propers.value where texts.type=? and texts.filter_type=? order by propers.key, texts.default_order limit 1",
            (propers_json, "collect", "proper"),
        )
        collect_text = resolve_canonical_row(collect_text)
    proper_overrides = saved_data.get("proper_overrides")
    collect_override = _resolve_proper_override(
        db, proper_overrides, "collect_of_the_day"
    )
    if collect_override:
        collect_text = resolve_canonical_row(collect_override)
    preface_override = _resolve_proper_override(db, proper_overrides, "proper_preface")
    if preface_override and not special:
        proper_preface = resolve_canonical_row(preface_override)

    offertory_sentence = resolve_canonical_row(offertory_sentence)

    subcycle = observance.subcycle if observance else None
    readings = _build_lesson_readings(propers_list, subcycle)
    bible_translation = resolve_default_bible_translation(
        (saved_data or {}).get("default_bible_translation")
    )
    plain_lesson_defaults = {
        "lesson_1_reference": _format_lesson_reference(readings.get(1)),
        "psalm_reference": _format_lesson_reference(readings.get(2)),
        "lesson_2_reference": _format_lesson_reference(readings.get(3)),
        "gospel_reference": _format_lesson_reference(readings.get(5)),
    }
    lesson_defaults = {
        "lesson_1_reference": _render_lesson_reference(
            plain_lesson_defaults["lesson_1_reference"],
            bible_translation,
            lesson=readings.get(1),
            link_lesson_references=link_lesson_references,
        ),
        "psalm_reference": _render_lesson_reference(
            plain_lesson_defaults["psalm_reference"],
            bible_translation,
            lesson=readings.get(2),
            link_lesson_references=link_lesson_references,
        ),
        "lesson_2_reference": _render_lesson_reference(
            plain_lesson_defaults["lesson_2_reference"],
            bible_translation,
            lesson=readings.get(3),
            link_lesson_references=link_lesson_references,
        ),
        "gospel_reference": _render_lesson_reference(
            plain_lesson_defaults["gospel_reference"],
            bible_translation,
            lesson=readings.get(5),
            link_lesson_references=link_lesson_references,
        ),
    }

    propers = {
        "acclamation": (
            acclamation["text"] if acclamation else "*Error: No acclamation found.*"
        ),
        "collect_of_the_day": (
            collect_text["text"]
            if collect_text
            else "*Error: No collect found for this date.*"
        ),
        "lesson_1_reference": lesson_defaults.get("lesson_1_reference")
        or "*Error: No first lesson found.*",
        "psalm_reference": lesson_defaults.get("psalm_reference")
        or "*Error: No psalm found.*",
        "lesson_2_reference": lesson_defaults.get("lesson_2_reference")
        or "*Error: No second lesson found.*",
        "gospel_reference": lesson_defaults.get("gospel_reference")
        or "*Error: No gospel found.*",
        "offertory_sentence": (
            offertory_sentence["text"]
            if offertory_sentence
            else "*Error: No offertory sentence found.*"
        ),
        "proper_preface": (
            proper_preface["text"]
            if proper_preface
            else "*Error: No proper preface found.*"
        ),
        "decalogue_text": (
            decalogue_text["text"]
            if decalogue_text
            else "*Error: No Decalogue text found.*"
        ),
    }
    if special in ("baptism", "confirmation"):
        from .pastoral import speaker

        propers["acclamation"] = speaker(propers["acclamation"], options)
    lesson_overrides = saved_data.get("lesson_overrides")
    if not isinstance(lesson_overrides, dict):
        lesson_overrides = {}
    override_map = {
        "lesson_1": "lesson_1_reference",
        "psalm": "psalm_reference",
        "lesson_2": "lesson_2_reference",
        "gospel": "gospel_reference",
    }
    if special in ("burial", "marriage", "vigil"):
        lesson_overrides = {}
    if special in ("burial", "marriage", "palm", "friday", "saturday", "vigil"):
        from .passion import appointments

        fixed, cues = appointments(options, saved_service["service_date"])
        propers.update(cues)
        for key, reference in fixed.items():
            prop = key + "_reference"
            override_map[key] = prop
            plain_lesson_defaults[prop] = reference
            propers[prop] = _render_lesson_reference(
                reference,
                bible_translation,
                link_lesson_references=link_lesson_references,
            )
        lesson_overrides = {k: v for k, v in lesson_overrides.items() if k not in fixed}
        from .reading_choices import selections

        lesson_overrides["_readings"] = {
            k: v for k, v in selections(lesson_overrides).items() if k not in fixed
        }
    for override_key, prop_key in override_map.items():
        custom_value = lesson_overrides.get(override_key)
        if custom_value:
            plain_lesson_defaults[prop_key] = custom_value
            propers[prop_key] = _render_lesson_reference(
                custom_value,
                bible_translation,
                link_lesson_references=link_lesson_references,
            )
    resolved = resolve_readings(
        lesson_overrides, reading_destination, link_lesson_references
    )
    for key, prop in override_map.items():
        if key in resolved:
            propers[prop] = resolved[key][0]
    # Return the same resolved IDs and citations used by this rendering.
    # Preserve plain citations even when the page shows a linked reference.
    if selected_fragments is not None:
        selected_fragments.update(plain_lesson_defaults)
        selected_fragments.update(
            collect_of_the_day=collect_text,
            proper_preface=proper_preface,
            offertory_sentence=offertory_sentence,
        )
    service_title = (
        (observance.name or observance.alternative_name) if observance else ""
    )
    if special:
        personal_title = saved_service.get("title")
        service_title = (
            personal_title
            if personal_title and personal_title not in (title, service_title)
            else ""
        )
    service_date_display = ""
    if saved_service and saved_service.get("service_date"):
        try:
            parsed_date = date.fromisoformat(saved_service["service_date"])
            service_date_display = parsed_date.strftime("%A, %B %-d, %Y")
        except ValueError:
            service_date_display = ""
    generated_at = datetime.now()
    generated_at_display = (
        f"{generated_at.strftime('%B')} {generated_at.day}, {generated_at.year} "
        f"at {generated_at.strftime('%I:%M %p').lstrip('0')}"
    )
    context = {
        "title": title,
        "rite": rite_name,
        "service_title": service_title,
        "service_date_display": service_date_display,
        "generated_at_display": generated_at_display,
        **propers,
    }
    house_slot_context = dict(context)
    house_slot_context.update(
        {key: value for key, value in plain_lesson_defaults.items() if value}
    )
    house_slot_context.update(
        {
            prop: resolved[key][0]
            for key, prop in override_map.items()
            if key in resolved
        }
    )
    supporting_rows = {
        "acclamation": acclamation,
        "collect_of_the_day": collect_text,
        "offertory_sentence": offertory_sentence,
        "proper_preface": proper_preface,
        "decalogue_text": decalogue_text,
    }
    house_fragment_keys = {
        key
        for key, row in supporting_rows.items()
        if row and row.get("house_use_applied")
    }
    stale_house_fragment_keys = {
        key
        for key, row in supporting_rows.items()
        if row and row.get("house_use_stale")
    }

    positions = {}
    rendered = []
    for item in ordinaries:
        source_text = item.get("text") or ""
        applied_fragment_keys = sorted(
            key
            for key in house_fragment_keys
            if (
                re.search(r"{{\s*" + re.escape(key) + r"\b", source_text)
                or key in house_use_slot_keys(source_text)
            )
        )
        if item.get("type") == "custom":
            rendered_text = source_text
            rendered_title = item.get("title") or ""
        else:
            if item.get("house_use_applied"):
                rendered_text = render_house_use_slots(source_text, house_slot_context)
            else:
                rendered_text = render_template_text(source_text, context)
            rendered_title = render_template_text(item.get("title"), context)
        if (resolved or document_details) and item.get("type") != "custom":
            for key, prop in override_map.items():
                if prop in house_use_slot_keys(source_text) or re.search(
                    r"{{\s*" + prop + r"\b", source_text
                ):
                    positions[key] = len(rendered)
                    if key in resolved:
                        ref, body = resolved[key]
                        rendered_text = with_reading_text(rendered_text, ref, body)
        # Keep liturgical headings and speech canonical. Navigation and
        # Planning Center use the more specific title to identify repeats.
        token = item.get("token")
        detail = item.get("detailed_title")
        if token != source_token(token):
            detail = placement_title(token, detail or rendered_title)
        rendered.append(
            {
                "token": token,
                "title": rendered_title,
                "detailed_title": detail,
                "text": rendered_text,
                "type": item.get("type"),
                "canonical_type": item.get("canonical_type"),
                "house_use_applied": bool(item.get("house_use_applied")),
                "house_use_embedded": bool(applied_fragment_keys),
                "house_use_content": bool(
                    item.get("house_use_applied") or applied_fragment_keys
                ),
                "house_use_fragments": applied_fragment_keys,
                "house_use_stale": bool(
                    item.get("house_use_stale")
                    or stale_house_fragment_keys.intersection(applied_fragment_keys)
                ),
            }
        )
        if token != source_token(token):
            rendered[-1]["separate_heading"] = True
    if document_details:
        for key, position in positions.items():
            rendered[position]["document_key"] = key
    add_extra_readings(rendered, resolved, positions)
    if document_details:
        from .reading_choices import selections
        from .scripture import SOURCES

        choices = selections(lesson_overrides)
        for row in rendered:
            if row["token"] in (
                "special:burial:second_psalm",
                "special:burial:delayed_lesson",
            ):
                row["document_reading"] = dict(
                    key=(
                        "psalm" if row["token"].endswith("second_psalm") else "lesson_1"
                    ),
                    reference=row["text"].strip("*"),
                    full=False,
                    source=SOURCES.get(bible_translation, "selected translation"),
                )
                continue
            if row["token"].startswith("special:vigil:lesson_"):
                from .vigil_lessons import DATA

                n = int(row["token"].split("_")[-1])
                row["document_reading"] = dict(
                    key=f"lesson_1:{n}",
                    reference=DATA[n - 1][1],
                    full=False,
                    source=SOURCES.get(bible_translation, "selected translation"),
                )
                continue
            key = row.pop("document_key", None)
            if row["type"] == "reading":
                key = row["token"].removeprefix("reading:")
            if not key:
                continue
            reference, body = resolved.get(key, ("", None))
            if not reference:
                reference = propers[override_map[key]]
            source = choices.get(key, {})
            code = source.get("source") if isinstance(source, dict) else None
            row["document_reading"] = dict(
                key=key,
                reference=reference,
                full=bool(body),
                source=SOURCES.get(
                    code if isinstance(code, str) and code else bible_translation,
                    "selected translation",
                ),
            )
    if include_metadata:
        return {
            "title": title,
            "rite": "Book of Common Prayer 2019" if special else rite_name,
            "service_title": service_title,
            "service_date_display": service_date_display,
            "service_date": saved_service.get("service_date"),
            "generated_at_display": generated_at_display,
            "service_option_values": saved_data.get("service_option_values") or {},
            "ordinaries": rendered,
        }
    return rendered


def _render_lesson_reference(
    reference_text,
    bible_translation,
    lesson=None,
    link_lesson_references=True,
):
    if not reference_text:
        return None
    if not link_lesson_references:
        return reference_text
    return format_lesson_reference_with_biblia(
        reference_text,
        bible_translation,
        lesson=lesson,
    )
