"""Good Friday, 2019 BCP fifth printing pp. 565–577, © Anglican Church in North America."""

from .office_prayers import CONTEMPORARY, TRADITIONAL
from .special_palm import PASSION, PASSION_OPTIONS, validate_readers

OPTIONS = {
    "special.friday_leader": (
        "Officiant",
        {"priest": "Bishop or priest", "deacon": "Deacon", "lay": "Lay reader"},
    ),
    **PASSION_OPTIONS,
    "special.cross": ("Devotion before the Cross", {"yes": "Include", "no": "Omit"}),
    "special.reproaches": ("The Reproaches", {"yes": "Include", "no": "Omit"}),
    "special.anthem_one": ("We glory in your Cross", {"no": "Omit", "yes": "Include"}),
    "special.anthem_two": ("We adore you, O Christ", {"no": "Omit", "yes": "Include"}),
    "special.reserved": (
        "Communion",
        {"no": "No Communion", "yes": "From the reserved Sacrament"},
    ),
}


def validate(options):
    validate_readers(options)
    for key, (label, choices) in OPTIONS.items():
        if key in PASSION_OPTIONS or key not in options:
            continue
        if not isinstance(options[key], str) or options[key] not in choices:
            raise ValueError(f"Check your selection for {label}.")
    if (
        options.get("special.reserved") == "yes"
        and options.get("special.friday_leader", "priest") != "priest"
    ):
        raise ValueError(
            "A bishop or priest must pronounce absolution before Communion from the reserved Sacrament."
        )


_ENTRANCE = """*On this day the ministers enter in silence.*

*All then kneel for silent prayer.*

*The Officiant rises and may say*

All we like sheep have gone astray;  \nwe have turned every one to his own way,  \n*People* **And the Lord has laid on him the iniquity of us all.**"""

_COLLECT = """*The Officiant says*

Let us pray.

Almighty God, we beseech you graciously to behold this your family, for whom our Lord Jesus Christ was willing to be betrayed and given into the hands of sinners, and to suffer death upon the Cross; who now lives and reigns with you and the Holy Spirit, one God, for ever and ever. **Amen.**"""

_BIDDING = """*All standing, the Officiant says*

Dear People of God: Our heavenly Father sent his Son into the world, not to condemn the world, but that the world through him might be saved; that all who believe in him might be delivered from the power of sin and death, and become heirs with him of everlasting life.

We pray, therefore, for people everywhere according to their needs.

*The biddings may be read by a Deacon or other person appointed. The Officiant says the Collects. The People may be directed to stand or kneel.*"""

_COLLECTS = (
    (
        "Let us pray for the holy Church throughout the world: that the Lord our God may preserve her in unity, peace, and safety, bringing into divine subjection all powers and principalities; and that he may grant us to dwell in such peace and tranquility that we may show forth the glory of God.",
        "Almighty Father, we pray for your holy catholic Church. Fill it with all truth, in all truth, with all peace. Where it is corrupt, purify it; where it is in error, direct it; where in anything it is amiss, reform it; where it is right, strengthen it; where it is in want, provide for it; where it is divided, reunite it; for the sake of Jesus Christ your Son our Savior. **Amen.**",
    ),
    (
        "Let us pray for N. our Bishop and for N. our Archbishop: that the Lord our God, who has appointed them to this office, may preserve them in health and safety for the governance of God’s holy people.",
        "Almighty and everlasting God, whose judgment upholds all things both in heaven and on earth: as you have appointed these your servants to be our Bishops, so also defend them by your mercy against all adversities; that we, acknowledging you as the great Shepherd and Overseer of our souls, may so prosper by their care that we may bring forth the fruit of righteousness; through Jesus Christ our Lord. **Amen.**",
    ),
    (
        "Let us pray for all Bishops, Priests, and Deacons; and for all God’s holy People.",
        "Almighty and everlasting God, by whose Spirit the whole body of your faithful people is governed and sanctified: Receive our supplications and prayers which we offer before you for all members of your holy Church, that in their vocation and ministry they may truly and devoutly serve you; through our Lord and Savior Jesus Christ. **Amen.**",
    ),
    (
        "Let us pray for N. our President/Sovereign/Prime Minister, and for all in Civil Authority; that they, knowing whose ministers they are, may above all things seek God’s honor and glory: and that we, remembering whose authority they bear, may faithfully and obediently honor them in accordance with God’s holy Word.",
        "Almighty God, whose kingdom is everlasting and whose power is infinite: We commend our nation to your merciful care, that being guided by your Providence, we may dwell secure in your peace. Grant to our President/Sovereign/Prime Minister, and to all in authority, wisdom and strength to know and to do your will. Fill them with the love of truth and righteousness; and make them ever mindful of their calling to serve this people in your fear; through Jesus Christ our Lord. **Amen.**",
    ),
    (
        "Let us pray for those who are preparing for Holy Baptism [especially _______]: that the Lord our God may open their hearts to his grace and mercy; that by the washing of regeneration they may obtain the remission of all their sins, and be found faithful servants of our Lord Jesus Christ.",
        "Almighty and everlasting God, you multiply your Church in every generation: Grant the gifts of faith and understanding to those being instructed in your holy Word; that being washed in the waters of Baptism, they may be born again and numbered among your adopted children; through Jesus Christ our Lord. **Amen.**",
    ),
    (
        "Let us pray to God the Father Almighty, that he would cleanse the world from all evil; deliver it from pestilence and famine; set free those who are in captivity; restore the sick to health; and bring those who travel to a haven of safety.",
        "Gracious God, the comfort of all who sorrow, the strength of all who suffer: Let the cry of those in misery and need come to you, that they may find your mercy present with them in all their afflictions; and give us, we pray, the strength to serve them for the sake of him who suffered for us, your Son Jesus Christ our Lord. **Amen.**",
    ),
    (
        "Let us pray for all who are in heresy or schism: that the Lord our God may deliver them from all false doctrine, and restore them to the faith and unity of the one holy catholic and apostolic Church.",
        "O God of truth and love, who desires not the death of sinners but rather that they should turn from their wickedness and live: Look with mercy on those who are deceived by the lies of the world, the flesh, and the devil; that the hearts of those who have gone astray may be restored to wisdom and return to the way of truth in the unity of your holy Church; through Jesus Christ our Lord. **Amen.**",
    ),
    (
        "Let us pray for the Jewish people: that the Lord our God may look graciously upon them, and that they may come to know Jesus as the Messiah, and as the Lord of all.",
        "Almighty and everlasting God, you established your covenant with Abraham and his seed: Hear the prayers of your Church, that the people through whom you brought blessing to the world may also receive the blessing of salvation, through Jesus Christ our Lord. **Amen.**",
    ),
    (
        "Let us pray for all those who do not believe in Christ, that the Holy Spirit may enlighten them through the Gospel and bring them into the way of salvation.",
        "Merciful God, creator of all the peoples of the earth and lover of souls: Have compassion on all who do not know you as you are revealed in your Son Jesus Christ; let your Gospel be preached with grace and power to those who have not heard it; turn the hearts of those who resist it; and bring home to your fold those who have gone astray; that there may be one flock under one Shepherd, Jesus Christ our Lord. **Amen.**",
    ),
    (
        "Let us commit ourselves to our God, and pray for the grace of a holy life, that, with all who have died in the peace of Christ, and those whose faith is known to God alone, we may be accounted worthy to enter into the fullness of the joy of our Lord, and receive the crown of life in the day of resurrection.",
        "O God of unchangeable power and eternal light: Look favorably on your whole Church, that wonderful and sacred mystery; by the effectual working of your providence, carry out in tranquility the plan of salvation; let the whole world see and know that things which were cast down are being raised up, and things which had grown old are being made new, and that all things are being brought to their perfection by him through whom all things were made, your Son Jesus Christ our Lord. **Amen.**",
    ),
)

_REPROACHES = """O my people, what have I done to you?
How have I wearied you? Testify against me.
I brought you forth from the land of bondage,
and led you through the waters of salvation,
and you have prepared a Cross for your Savior.

Holy God,
Holy and Mighty,
Holy Immortal One,
Have mercy upon us.

I led you through the desert forty years,
and fed you with the bread of heaven;
I brought you into the land of promise,
and you have prepared a Cross for your Savior.

Holy God,
Holy and Mighty,
Holy Immortal One,
Have mercy upon us.

What could I have done for you that I have not done?
I planted you, my vineyard, to bear sweet fruit;
but you have become very bitter to me,
and gave me vinegar for my thirst.

Holy God,
Holy and Mighty,
Holy Immortal One,
Have mercy upon us.

I passed over your first-born and delivered them from death,
and you have delivered me into the hands of my enemies;
I led you in the pillar of cloud,
and you have led me into the judgment hall of Pilate.
O my people, what have I done to you?
How have I wearied you? Testify against me.

Holy God,
Holy and Mighty,
Holy Immortal One,
Have mercy upon us.

I struck down the kings of the Canaanites for your sake,
and you struck my head with a reed;
I gave you a royal inheritance,
and you have crowned my head with thorns.
O my people, what have I done to you?
How have I wearied you? Testify against me.

Holy God,
Holy and Mighty,
Holy Immortal One,
Have mercy upon us.

I opened the rock and gave you to drink from the water of life,
and you have opened my side with a spear.
I raised you on high with great power,
and you have hanged me high upon the Cross.
O my church, what have I done to you?
How have I wearied you? Testify against me.

Holy God,
Holy and Mighty,
Holy Immortal One,
Have mercy upon us."""

_ANTHEM_ONE = """We glory in your Cross, O Lord,
and praise and glorify your holy resurrection;
for by virtue of your Cross
joy has come to the whole world.
May God be merciful to us and bless us,
show us the light of his countenance, and come to us.
Let your ways be known upon earth,
your saving health among all nations.
Let the peoples praise you, O God;
let all the peoples praise you.
We glory in your Cross, O Lord,
and praise and glorify your holy resurrection;
for by virtue of your Cross
joy has come to the whole world."""

_ANTHEM_TWO = """We adore you, O Christ, and we bless you,
because by your holy Cross you have redeemed the world.
If we have died with him, we shall also live with him;
if we endure, we shall also reign with him.
We adore you, O Christ, and we bless you,
because by your holy Cross you have redeemed the world."""

_CONFESSION = """Almighty God, Father of our Lord Jesus Christ,
maker and judge of us all:
We acknowledge and lament our many sins and offenses,
which we have committed by thought, word, and deed
against your divine majesty,
provoking most justly your righteous anger against us.
We are deeply sorry for these our transgressions;
the burden of them is more than we can bear.
Have mercy upon us,
Have mercy upon us, most merciful Father;
for your Son our Lord Jesus Christ’s sake,
forgive us all that is past;
and grant that we may evermore serve and please you in newness of life,
to the honor and glory of your Name;
through Jesus Christ our Lord. Amen."""

_ABSOLUTION = """Almighty God, our heavenly Father, who in his great mercy has promised forgiveness of sins to all those who sincerely repent and with true faith turn to him, have mercy upon you, pardon and deliver you from all your sins, confirm and strengthen you in all goodness, and bring you to everlasting life; through Jesus Christ our Lord. **Amen.**"""

_CONCLUSION = """Lord Jesus Christ, Son of the living God, we pray you to set your passion, Cross, and death between your judgment and our souls, now and in the hour of our death. Give mercy and grace to the living; peace and rest to the dead; to your holy Church unity and concord; and to us sinners everlasting life and glory; for with the Father and the Holy Spirit you live and reign, one God, now and for ever. **Amen.**"""


_CROSS = """*A wooden cross may now be brought into the church and placed in the sight of the people. The following antiphon may be said or sung three times as the cross is being uncovered.*

Behold the wood of the Cross, on which was hung the world’s Salvation.  \n*People* **O come, let us adore him.**"""

_INVITATION = """*The Deacon or other person appointed says the following*

All who truly and earnestly repent of your sins, and seek to be reconciled with your neighbors, and intend to lead the new life, following the commandments of God, and walking in his holy ways: draw near with faith and make your humble confession to Almighty God.

*Silence*

*The Deacon and People kneel as able and pray*"""

_DISTRIBUTION = """*Facing the People, the Officiant may say the following invitation*

Behold the Lamb of God, behold him who takes away the sins of the world.
###### John 1:29 T

*The Ministers receive the Sacrament, and then immediately deliver it to the People.*"""


def _prayer(options, reserved):
    prayer = (
        CONTEMPORARY
        if options.get("lords_prayer.form") == "contemporary"
        else TRADITIONAL
    )
    # The concluding doxology is customarily omitted in both places (pp. 576–577).
    prayer = prayer.split("\nFor ", 1)[0] + " Amen."
    invitation = (
        "*The Officiant then says*\n\nAnd now as our Savior Christ has taught us, we are bold to pray:\n\n"
        if reserved
        else ""
    )
    return (
        invitation
        + "*Officiant and People*\n\n**"
        + prayer.replace("\n", "  \n")
        + "**"
    )


def sequence(options):
    validate(options)
    prayers = "\n\n".join(
        f"{bidding}\n\n*Silence*\n\n{collect}" for bidding, collect in _COLLECTS
    )
    items = [
        ("entrance", "The Entrance", _ENTRANCE),
        ("friday_collect", "The Collect of the Day", _COLLECT),
        "first_lesson",
        "psalm",
        "second_lesson",
        PASSION,
        "sermon",
        (
            "solemn_collects",
            "The Solemn Collects",
            "*A hymn may be sung.*\n\n" + _BIDDING + "\n\n" + prayers,
        ),
    ]
    if options.get("special.cross", "yes") == "yes":
        items.append(("cross", "Devotion before the Cross", _CROSS))
    if options.get("special.reproaches", "yes") == "yes":
        text = "\n\n".join(
            verse.replace("\n", "  \n") for verse in _REPROACHES.split("\n\n")
        )
        items.append(("reproaches", "The Reproaches", text))
    if options.get("special.anthem_one") == "yes":
        items.append(
            ("anthem_one", "We glory in your Cross", _ANTHEM_ONE.replace("\n", "  \n"))
        )
    if options.get("special.anthem_two") == "yes":
        items.append(
            ("anthem_two", "We adore you, O Christ", _ANTHEM_TWO.replace("\n", "  \n"))
        )
    if items[-1][0] == "solemn_collects":
        hymn = "*A hymn or anthem may be sung.*"
    else:
        hymn = "*The hymn “Sing, my tongue, the glorious battle,” or some other hymn extolling the glory of the Cross, may then be sung.*"
    key, title, text = items[-1]
    items[-1] = (key, title, text + "\n\n" + hymn)
    reserved = options.get("special.reserved") == "yes"
    if reserved:
        items.extend(
            [
                (
                    "friday_confession",
                    "Confession",
                    _INVITATION + "\n\n**" + _CONFESSION.replace("\n", "  \n") + "**",
                ),
                (
                    "friday_absolution",
                    "Absolution",
                    "*The Bishop or Priest stands and says*\n\n" + _ABSOLUTION,
                ),
            ]
        )
    items.append(("friday_prayer", "The Lord’s Prayer", _prayer(options, reserved)))
    if reserved:
        items.append(
            ("distribution", "Communion from the reserved Sacrament", _DISTRIBUTION)
        )
    items.append(
        (
            "conclusion",
            "Concluding Prayer",
            _CONCLUSION + "\n\n*The Ministers and People depart in silence.*",
        )
    )
    return items
