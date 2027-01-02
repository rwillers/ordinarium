from ordinarium.editions import resolve_edition, frozen_payload
from ordinarium.pco_sync import _load_service_plan
from ordinarium.special import AST, choices
from ordinarium.liturgical_dates import resolve_season
from datetime import date
import pytest


@pytest.mark.parametrize(
    "slug,day,marker",
    [
        ("ash", "2027-02-10", "Imposition of ashes"),
        ("palm", "2027-03-21", "The Passion"),
        ("maundy", "2027-03-25", "Stripping of the Altar"),
        ("friday", "2027-03-26", "The Solemn Collects"),
        ("saturday", "2027-03-27", "The Grace"),
        ("vigil", "2027-03-27", "The Easter Acclamation"),
        ("vigil", "2027-03-28", "The Easter Acclamation"),
    ],
)
def test_special_outputs(app, auth_client, service_factory, slug, day, marker):
    client, owner = auth_client
    assert slug in choices(day)
    service_factory(
        owner,
        835,
        rite=AST,
        service_date=day,
        season=resolve_season(date.fromisoformat(day)),
        service_option_values={"special.rite": slug},
    )
    with app.app_context():
        fixed = frozen_payload(resolve_edition(835, owner, "share"))
        _, items = _load_service_plan(835, owner)
        assert marker in str(items)
        assert len({i["token"] for i in items}) == len(items)
        for audience in ("reader", "bulletin", "order", "musician", "celebrant"):
            edition = resolve_edition(835, owner, "word", audience=audience)
            assert edition["context"]["rite"] == "Book of Common Prayer 2019"
            assert edition["context"]["title"] != edition["context"]["service_title"]
            assert (
                not edition["blocked"] and edition["context"]["ordinaries"]
            ), edition.get("review")
    path = "/service/835"
    for suffix in ("", "/view", "/export.docx", "/export.pdf"):
        response = client.get(path + suffix)
        assert response.status_code == 200, suffix
        if suffix.endswith(".pdf"):
            assert response.data.startswith(b"%PDF")
        if suffix.endswith(".docx"):
            assert response.data.startswith(b"PK")
    assert marker in client.get(path + "/view").text
    assert (
        client.post(
            path + "/service-options", json={"option_values": {"special.rite": "other"}}
        ).status_code
        == 400
    )
    if slug == "ash":
        assert client.post(
            path + "/service-options", json={"option_values": {"special.ashes": "no"}}
        ).json["ok"]
        assert marker not in client.get(path + "/view").text
        assert marker in str(fixed)


def test_special_custom_anchor_and_preface(auth_client, service_factory):
    client, owner = auth_client
    service_factory(
        owner,
        839,
        rite=AST,
        service_date="2027-02-10",
        season="Lent",
        service_option_values={"special.rite": "ash", "special.ashes": "no"},
    )
    path = "/service/839"
    assert (
        client.post(
            path + "/proper-override", data=dict(proper_key="proper_preface")
        ).status_code
        == 400
    )
    for anchor in ("invitation", "ashes"):
        assert (
            client.post(
                path + "/custom-element",
                data=dict(
                    title="Music " + anchor,
                    text="Choir",
                    insert_after="special:ash:" + anchor,
                    autosave=1,
                ),
            ).status_code
            == 200
        )
        assert client.post(
            path + "/service-options", json={"option_values": {"special.ashes": "yes"}}
        ).json["ok"]
    page = client.get(path + "/view").text
    assert (
        page.index("Music invitation")
        < page.index("Imposition of ashes")
        < page.index("Music ashes")
        < page.index("Psalm 51")
    )
    assert "One or more Lessons" not in page
