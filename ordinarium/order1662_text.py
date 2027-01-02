"""2019 BCP, Anglican Standard Text with the ordering on pp. 142–143."""

from .placements import EXHORTATION as EXHORTATION_TOKEN, OPENING

# The Exhortation, Book of Common Prayer (2019), pp. 147–148.
# © 2019 Anglican Church in North America. Fifth printing.
EXHORTATION = """Dearly beloved in the Lord: if you intend to come to the Holy Communion of the Body and Blood of our Savior Jesus Christ, you must consider how Saint Paul, in his First Letter to the Corinthians, exhorts us all diligently to examine ourselves before we presume to eat of that Bread, and drink of that Cup. For as the benefit is great, if we receive that holy Sacrament with a truly penitent heart and lively faith, spiritually eating the Flesh of Christ and drinking his Blood, so that we might be made one with Christ and he with us; so also is the danger great, if we receive these gifts unworthily. For then we become guilty of profaning the Body and Blood of Christ our Savior, and we eat and drink to our own condemnation.

Therefore, judge yourselves lest you be judged by the Lord. First, examine your life by the rule of God’s commandments. Wherever you have offended, either by thought, word, or deed, confess your sins to Almighty God, with the full intention to amend your life. Be ready to make restitution for all injuries and wrongs you have done to others; and also be ready to forgive others who have offended you: for otherwise, if you unworthily receive Holy Communion, you will increase your own condemnation. Therefore, repent of your sins, or else do not come to God’s Holy Table.

If you have come here today with a troubled conscience, and you need help and counsel, come to me, or to some other Priest, and confess your sins, that you may receive godly counsel, direction, and absolution. To do so will both satisfy your conscience and remove any scruples or doubt.

Above all, each of us should give humble and hearty thanks to God for the redemption of the world by the death and passion of our Savior Jesus Christ. He humbled himself, even to death on a Cross, for us sinners who lay in darkness and in the shadow of death, that he might make us children of God, and exalt us to everlasting life.

Because of his exceedingly great love for us, our Savior Jesus Christ has instituted and ordained these holy mysteries as pledges of his love, and for a continual remembrance of his death and passion, to our great and endless comfort.

To him, therefore, with the Father and the Holy Spirit, let us give continual thanks, as is our duty and our joy, submitting ourselves entirely to his holy will and striving to serve him in holiness and righteousness all the days of our life. **Amen.**"""

_INCOMPATIBLE = "*Error: No compatible wording found.*"
_PRAYER_RUBRIC = "*Celebrant and People together pray*"
_EXHORTATION_RUBRIC = "*The Celebrant may then say the Exhortation.*"


def exhortation_item():
    # This supplement belongs to neither the intercessions nor their
    # house-use replacement, even when its placement follows that source.
    return dict(
        id=None,
        token=EXHORTATION_TOKEN,
        title="The Exhortation",
        detailed_title=None,
        text=EXHORTATION,
        type="text",
        canonical_type="ordinarium",
        default_order=None,
        house_use_applied=False,
        house_use_stale=False,
        house_use_slots=(),
        house_use_supporting_configured=False,
        house_use_supporting_fragments=[],
    )


def apply_order_text(rows, options, *, planning=False):
    """Adjust canonical rows in place after selecting their liturgical variants.

    In Plan the row title still drives option lookup. Only update the label.
    The rendered edition instead receives the actual heading.
    """
    by_token = {row["token"]: row for row in rows}
    for token in (
        "text:1275",
        "text:1282",
        OPENING,
        "text:1283",
        "text:1288",
    ):
        row = by_token.get(token)
        if row and row.get("house_use_applied"):
            # A later parish wording change can invalidate an existing plan.
            # Never split or redistribute the local text as a stock segment.
            if not planning:
                row["text"] = _INCOMPATIBLE
            del by_token[token]

    law = by_token.get("text:1264")
    if (
        law
        and not law.get("house_use_applied")
        and options.get("law.form") == "decalogue"
    ):
        if planning:
            law["placement_label"] = "The Decalogue"
            law["text"] = "*Then follows the Decalogue (page 100).*"
        else:
            law["title"] = "The Decalogue"

    intercessions = by_token.get("text:1275")
    if intercessions:
        intercessions["text"] = (
            intercessions["text"].rstrip().removesuffix(_EXHORTATION_RUBRIC).rstrip()
        )

    opening = by_token.get(OPENING)
    if opening:
        # At the beginning there is no transition from a preceding prayer.
        _, rubric, prayer = opening["text"].partition(_PRAYER_RUBRIC)
        opening["text"] = rubric + prayer if rubric else _INCOMPATIBLE

    # p. 116: retain the invocation (†). Distribution begins at ‡.
    consecration = by_token.get("text:1282")
    remainder = _INCOMPATIBLE
    if consecration:
        first, mark, last = consecration["text"].partition("‡")
        if mark and first.strip() and last.strip() and mark not in last:
            consecration["text"] = first.replace("†", "").rstrip()
            remainder = last.lstrip()
        else:
            consecration["text"] = _INCOMPATIBLE
    post = by_token.get("text:1288")
    if post and options.get("order1662.ending") == "remainder":
        post["text"] = remainder
