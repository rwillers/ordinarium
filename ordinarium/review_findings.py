"""Inspect one rendered service without modifying it or storing Scripture."""

import json
import re

from flask import has_app_context

from .db import get_database_gateway
from .placements import source_token, placement_title
from .plan_tokens import parse_plan_tokens
from .reading_choices import reading_label, selections
from .scripture import resolve_passage
from .service_option_registry import (
    SERVICE_OPTION_DEFINITIONS,
    is_valid_service_option_value,
)

_UNRESOLVED = re.compile(r"{{\s*[A-Za-z_][^{}]*}}|{%[^{}]*%}|\[\[[^\[\]]+\]\]")
_MISSING = re.compile(r"\*Error: No ([^*]+?) found(?: for this date)?\.\*")
_LESSONS = {
    "The Lessons (1)": "lesson_1",
    "The Lessons (2)": "lesson_2",
    "The Lessons (Psalter)": "psalm",
    "The Lessons (Gospel)": "gospel",
}
_SECTIONS = {
    "law": "The Summary of the Law",
    "penitential_song": "The Kyrie",
    "kyrie": "The Kyrie",
    "lords_prayer": "The Lord’s Prayer",
    "creed": "The Nicene Creed",
    "comfortable_words": "The Comfortable Words",
    "confession": "The Confession and Absolution of Sin",
    "consecration": "The Prayer of Consecration",
    "fraction": "The Fraction",
    "humble_access": "The Prayer of Humble Access",
    "communion": "The Ministration of Communion",
    "post_communion": "The Post Communion Prayer",
    "dismissal": "The Dismissal",
    "prayers": "The Prayers of the People",
    "psalm": "The Lessons (Psalter)",
}


def _option_issues(rite, options, tokens):
    for name, value in options.items():
        definition = SERVICE_OPTION_DEFINITIONS.get(name, {})
        if value is not None and not isinstance(value, (str, list)):
            valid = False
        elif isinstance(value, list) and definition.get("input_type") != "multi_select":
            valid = False
        else:
            valid = is_valid_service_option_value(rite, name, value)
        if not valid:
            section = _SECTIONS.get(name.split(".")[0])
            if name == "lords_prayer.opening_form":
                section = placement_title("text:1283:opening", "The Lord’s Prayer")
            label = definition.get("label", "Saved option")
            yield tokens.get(
                section, "date"
            ), f"{label} is unavailable for this rite. Choose another option or reset it."


def _omission_labels(service, disabled):
    from .office_plan import ROLES, role_title

    if service.get("rite") in ROLES:
        return {
            token: role_title(service["rite"], role)
            for token, role in ROLES[service["rite"]].items()
        }
    if not has_app_context() or not disabled:
        return {}
    labels = {}
    db = get_database_gateway()
    rows = db.fetch_all(
        """
        select 'text:'||id as token, coalesce(nullif(detailed_title,''),title) as label
        from texts where type='ordinarium' and filter_content=?
        and 'text:'||id in (select value from json_each(?))
        union all
        select 'custom:'||id,title from service_custom_elements where user_id=?
        and 'custom:'||id in (select value from json_each(?))""",
        (
            service.get("rite"),
            json.dumps([source_token(token) for token in disabled]),
            service.get("user_id"),
            json.dumps(disabled),
        ),
    )
    for row in rows:
        labels[row["token"]] = row["label"]
    return {
        token: placement_title(token, labels[source_token(token)])
        for token in disabled
        if source_token(token) in labels
    }


def _replacement_issues(data, tokens):
    # The renderer uses a default when a saved replacement disappears.
    # Confirm the stored IDs too, so a fallback never passes silently.
    if not has_app_context():
        return
    selections = data.get("proper_overrides") or {}
    for section, kind, identifier in (
        ("The Collect of the Day", "collect", selections.get("collect_of_the_day")),
        ("The Sursum Corda", "proper_preface", selections.get("proper_preface")),
        ("The Offertory", "offertory_sentence", data.get("offertory_sentence_id")),
    ):
        if identifier and section in tokens:
            match = get_database_gateway().fetch_one(
                "select id from texts where id=? and type=? and trim(text)!=''",
                (str(identifier), kind),
            )
            if not match:
                yield tokens[
                    section
                ], f"{section} has an unavailable selection. Choose another text or restore the default."


def findings(service, data, rows, destination):
    """Return actionable findings with stable keys for the existing Plan controls."""
    issues = []
    service = dict(service or {})

    def add(key, message, kind="block"):
        issues.append(dict(key=key, kind=kind, message=message))

    if not rows:
        add(
            "date",
            "No liturgy is available. Check the rite and the elements included in Plan.",
        )
        return issues
    tokens = {}
    enabled = set()
    for row in rows:
        token = row.get("token") or "date"
        title = row.get("detailed_title") or row.get("title") or "Untitled element"
        text = row.get("text") or ""
        custom = row.get("type") == "custom" or token.startswith("custom:")
        if not custom:
            tokens[title] = token
            if title in _LESSONS:
                enabled.add(_LESSONS[title])
        key = _LESSONS.get(title, token) if not custom else token
        # Both Eucharistic rites deliberately use an empty heading for the sermon.
        if not text.strip() and (custom or title != "The Sermon"):
            add(
                key,
                f"{title} is empty. Add text or remove the element from this service.",
            )
        elif _UNRESOLVED.search(text) or _UNRESOLVED.search(title):
            add(
                key,
                f"{title} contains an unresolved placeholder. Replace it before continuing.",
            )
        elif not custom and text == "*Error: No compatible wording found.*":
            add(
                key,
                f"{title} conflicts with parish wording. Review the local text or return to the default order.",
            )
        elif not custom and (missing := _MISSING.search(text)):
            add(
                key,
                f"{title} is missing the {missing[1]}. Check the date and select the text.",
            )
        if row.get("house_use_stale"):
            add(
                key,
                f"{title} uses a house version based on an earlier text. Check the wording.",
                "warning",
            )

    for key, message in _option_issues(
        service.get("rite"), data.get("service_option_values") or {}, tokens
    ):
        add(key, message)
    for key, message in _replacement_issues(data, tokens):
        add(key, message)
    disabled = parse_plan_tokens(service.get("text_disabled"))
    labels = _omission_labels(service, disabled)
    for token in dict.fromkeys(disabled):
        # The hidden Trisagion control mirrors the Kyrie checkbox in each rite.
        if labels.get(token) == "The Trisagion":
            continue
        if token not in tokens.values():
            label = labels.get(token) or (
                "A custom element" if token.startswith("custom:") else "An element"
            )
            add(
                token,
                f"{label} is excluded. Check that the omission is intentional.",
                "warning",
            )

    for key, choice in selections(data.get("lesson_overrides")).items():
        label = reading_label(key)
        if not isinstance(choice, dict):
            add(key, f"{label} has an invalid selection. Choose the reading again.")
            continue
        if choice.get("mode") == "omit":
            continue
        if key in _LESSONS.values() and key not in enabled:
            continue
        citation = choice.get("citation")
        source = choice.get("source")
        if not isinstance(citation, str) or not citation.strip():
            add(key, f"{label} needs a reference. Choose the reading again.")
            continue
        if not isinstance(source, str) or choice.get("display") not in (
            "reference",
            "full",
        ):
            add(key, f"{label} needs a translation and display choice.")
            continue
        # Planning Center receives only citations by design.
        if choice.get("display") == "full" and destination != "pco":
            result = resolve_passage(citation, source, "full", destination)
            if result.notice or not result.text.strip():
                reason = result.notice or "The requested text is unavailable."
                add(
                    key,
                    f"{label} · {citation}. {reason} Only the reference will appear.",
                    "warning",
                )
                issues[-1]["fallback"] = True
    return issues
