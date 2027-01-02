"""Shared pastoral service settings. Names belong to a single service."""

import unicodedata

TITLES = {
    "baptism": "Holy Baptism",
    "confirmation": "Confirmation, Reception and Reaffirmation",
    "marriage": "Holy Matrimony",
    "burial": "Burial of the Dead",
}
ROLES = {
    "burial": {"deceased": "Name of the deceased"},
    "marriage": {"groom": "Groom", "bride": "Bride"},
    "baptism": {
        "adults": "Adults for Baptism",
        "children": "Children for Baptism",
        "sponsors": "Sponsors",
        "parents": "Parents",
        "godparents": "Godparents",
    },
    "confirmation": {
        "confirmands": "People being confirmed",
        "received": "People being received",
        "reaffirming": "People reaffirming their vows",
        "presenters": "Presenters",
    },
}
PREFIX = "special.person_"
DISPLAY = "special.include_names"


def roles(slug):
    if slug == "confirmation":
        return {**ROLES["baptism"], **ROLES[slug]}
    return ROLES[slug]


def fields(slug):
    return {
        **{PREFIX + k: (label, None) for k, label in roles(slug).items()},
        DISPLAY: (
            "Names in service materials",
            {"omit": "Use placeholders", "show": "Include these names"},
        ),
    }


def anonymous(options):
    return {
        k: v for k, v in options.items() if not k.startswith(PREFIX) and k != DISPLAY
    }


def validate_names(options):
    for key, value in options.items():
        if key.startswith(PREFIX) and (
            not isinstance(value, str)
            or len(value) > 80
            or not any(c.isalpha() for c in value)
            or any(
                not (
                    c.isalpha()
                    or unicodedata.category(c) in {"Mn", "Mc"}
                    or c in " .,'’‘-‐‑"
                )
                for c in value
            )
        ):
            raise ValueError("Check the participant names.")


def visible(slug, options):
    from .special import module

    keys = set(module(slug).visible(options))
    people = set(roles(slug))
    if slug == "confirmation":
        order = options.get("special.confirmation_order", "standalone")
        if order == "renewal":
            people.clear()
        if order != "combined":
            people.difference_update(ROLES["baptism"])
        if options.get("special.confirmation_form") == "none":
            people.discard("confirmands")
        for field, role in [
            ("reception", "received"),
            ("reaffirmation", "reaffirming"),
        ]:
            if options.get("special.confirmation_" + field, "no") != "yes":
                people.discard(role)
    if slug in ("baptism", "confirmation"):
        candidates = options.get(f"special.{slug}_candidates", "adults")
        if candidates == "adults":
            people.difference_update(("children", "parents", "godparents"))
        if candidates == "children":
            people.difference_update(("adults", "sponsors"))
    if people:
        keys.add(DISPLAY)
        keys.update(PREFIX + k for k in people)
    return keys


def included_names(slug, options):
    validate_names(options)
    active = visible(slug, options) if options.get(DISPLAY) == "show" else set()
    names = {
        k: options[PREFIX + k]
        for k in roles(slug)
        if PREFIX + k in active and options.get(PREFIX + k)
    }
    return names


def render(slug, options, parts):
    names = included_names(slug, options)
    if names and slug in ("baptism", "confirmation"):
        yield (
            "participants",
            "Participants",
            "  \n".join(f"**{roles(slug)[k]}** · {v}" for k, v in names.items()),
        )
    for part in parts:
        if isinstance(part, tuple):
            key, title, text = part
            for role in roles(slug):
                marker = "{{ pastoral_" + role + " }}"
                full = slug == "marriage" and key in {
                    "banns",
                    "declaration",
                    "address",
                    "address_intention",
                }
                name = names.get(role, "N.N." if full else "N.")
                text = text.replace(marker + ".", name.rstrip(".") + ".").replace(
                    marker, name
                )
            part = key, title, text
        yield part


def communion(slug, options):
    return [
        "offertory",
        "sursum_corda",
        "sanctus",
        "consecration",
        "lords_prayer",
        "fraction",
        "humble_access",
        "agnus_dei",
        "communion",
    ]


def preface(slug, options):
    if (
        slug == "confirmation"
        and options.get("special.confirmation_order") == "combined"
    ):
        return "Baptism"
    return {
        "burial": "Burial or Commemoration of the Faithful Departed",
        "marriage": "Holy Matrimony",
        "baptism": "Baptism",
    }.get(slug)


def check_day(options, day):
    from .special import module, choices
    from .planning_time import ScheduleError

    slug = options.get("special.rite")
    if (
        slug in TITLES
        and {"friday", "saturday"}.intersection(choices(day))
        and module(slug).uses_communion(options)
    ):
        raise ScheduleError(
            "Choose a service without Communion on Good Friday or Holy Saturday."
        )


VARIANTS = {
    "burial": (
        "special.burial_plan",
        {
            "reception": "Reception of the Body",
            "committal": "The Committal",
            "delayed": "Delayed Committal",
        },
    ),
    "marriage": (
        "special.marriage_service",
        {
            "banns": "Banns of Marriage",
            "declaration": "Declaration of Intention",
            "signing": "Signing of the Declaration of Intention",
        },
    ),
}


def initiation_title(groups, combined):
    label = (
        " and ".join([", ".join(groups[:-1]), groups[-1]])
        if len(groups) > 1
        else groups[0]
    )
    return ("Holy Baptism with " if combined else "") + label


def display_title(options, title):
    """Update generated titles when the service changes. Preserve parish titles."""
    if not isinstance(options, dict):
        return title
    slug = options.get("special.rite")
    if slug == "confirmation":
        from itertools import combinations

        labels = ("Confirmation", "Reception", "Reaffirmation")
        renewal = "Renewal of Baptismal Vows"
        generated = {
            initiation_title(group, combined)
            for n in range(1, 4)
            for group in combinations(labels, n)
            for combined in (True, False)
        }
        if title and title != renewal and title not in generated:
            return title
        order = options.get("special.confirmation_order")
        if order == "renewal":
            return renewal
        groups = [
            label
            for label, enabled in zip(
                labels,
                (
                    options.get("special.confirmation_form") != "none",
                    options.get("special.confirmation_reception") == "yes",
                    options.get("special.confirmation_reaffirmation") == "yes",
                ),
            )
            if enabled
        ]
        return initiation_title(groups or labels, order == "combined")
    if slug in VARIANTS:
        key, variants = VARIANTS[slug]
        if not title or title == TITLES[slug] or title in variants.values():
            return variants.get(options.get(key), TITLES[slug])
    return title


def speaker(text, options):
    leader = options.get("special.baptism_leader")
    if (
        options.get("special.rite") == "confirmation"
        and options.get("special.confirmation_order") != "renewal"
    ):
        leader = "bishop"
    if leader not in ("deacon", "bishop"):
        return text
    return text.replace("Celebrant", leader.title()).replace(
        "Officiant", leader.title()
    )
