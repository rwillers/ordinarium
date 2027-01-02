"""Stable placements reference catalog texts without duplicating source wording."""

from dataclasses import dataclass
from .office_plan import ROLES


@dataclass(frozen=True)
class Rite:
    title: str
    roles: dict[str, str]


def _eucharist(first):
    roles = """
        acclamation purity law kyrie trisagion gloria collect
        first_lesson psalm second_lesson gospel sermon creed intercessions
        confession comfortable_words peace offertory sursum_corda sanctus
        consecration lords_prayer fraction humble_access agnus_dei communion
        post_communion blessing dismissal
    """.split()
    return Rite(
        "The Holy Eucharist", {f"text:{first+i}": role for i, role in enumerate(roles)}
    )


RITES = {
    **{name: Rite("The Daily Office", roles) for name, roles in ROLES.items()},
    "Anglican Standard Text": _eucharist(1262),
    "Renewed Ancient Text": _eucharist(68),
}
# Additional placements are opt-in. Never infer repeats from duplicate IDs,
# positions or arbitrary suffixes in untrusted plan data.
EXHORTATION = "text:1275:exhortation"
OPENING = "text:1283:opening"
PLACEMENTS = {OPENING: "Opening", EXHORTATION: "The Exhortation"}


def source_token(token):
    return token.rsplit(":", 1)[0] if token in PLACEMENTS else token


def placement_title(token, title):
    if token == EXHORTATION:
        return PLACEMENTS[token]
    return f"{title} · {PLACEMENTS[token]}" if token in PLACEMENTS else title


def is_stock_token(token, rite=None):
    if not isinstance(token, str):
        return False
    if rite in RITES:
        return source_token(token) in RITES[rite].roles
    if token in PLACEMENTS:
        return rite is None
    return token.startswith("text:") and token[5:].isdigit()


def role_for(token):
    if token == EXHORTATION:
        return "exhortation"
    source = source_token(token)
    for rite in RITES.values():
        if source in rite.roles:
            return rite.roles[source]
    return None


def title_for_rite(rite):
    return RITES[rite].title if rite in RITES else rite or "The Holy Eucharist"


def valid_placement_order(rite, order, disabled):
    """Old numeric rows may be implicit. An extra placement must be explicit."""
    if EXHORTATION in order and OPENING not in order:
        return False
    if len(set(order)) != len(order):
        return False
    for token in (*order, *disabled):
        if token.startswith("text:") and not is_stock_token(token, rite):
            return False
    return all(token in order for token in disabled if token in PLACEMENTS)


def placement_options(order, options):
    """Copy only preferences for placements present in the resulting order."""
    options = dict(options)
    if OPENING not in order:
        options.pop("lords_prayer.opening_form", None)
    if EXHORTATION not in order:
        options.pop("order1662.ending", None)
    return options
