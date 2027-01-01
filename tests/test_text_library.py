from ordinarium.db import get_db
from ordinarium.text_library import PAGE_SIZE

URL = "/services/text-library"


def test_search_and_reuse(app, auth_client, service_factory, user_factory):
    client, owner = auth_client
    other = user_factory(email="else@example.com")
    service_factory(
        owner,
        201,
        title="Old Sunday",
        service_date="2024-12-01",
        lesson_overrides={"gospel": "John (3:16–18)"},
    )
    service_factory(other, 202, title="Not yours", service_date="2024-12-02")
    service_factory(owner, 203, title="Future", service_date="2099-01-01")
    path = "/service/201"
    result = client.post(
        path + "/custom-element",
        data={
            "title": "Notice",
            "text": "Parish supper on Friday · By Alice",
            "autosave": "1",
        },
    )
    assert result.status_code == 200

    def search(**params):
        response = client.get(URL, query_string=params)
        assert response.status_code == 200
        assert response.cache_control.no_store
        return response.json["items"]

    rows = search(q="Parish supper")
    assert len(rows) == 1
    item = rows[0]
    assert item["source"] == "Old Sunday" and "By Alice" in item["excerpt"]
    for ref in ("Jn 3:16", "John (3:16-18)"):
        assert search(q=ref, kind="reading")[0]["value"] == "John (3:16–18)"
    for ref in ("Jn 3:1", "John 3:1", "John 3:16-1", "1 John 3:16"):
        assert not search(q=ref, kind="reading")
    for ref in ("John 3", "Jn. 3.16", "John 3:16"):
        assert search(q=ref, kind="reading")[0]["value"] == "John (3:16–18)"
    assert search(q="Almighty God")
    assert search(kind="collect_of_the_day")[0]["value"]
    assert search(kind="proper_preface")[0]["value"]
    assert search(kind="offertory_sentence")[0]["value"]
    assert {x["service_id"] for x in search()} == {201}
    assert {x["service_id"] for x in search(mode="recent")} == {201, 203}
    favorite = {k: item[k] for k in ("service_id", "token", "fingerprint")}
    favorite["favorite"] = "1"
    assert client.post(URL + "/favorite", data=favorite).json["favorite"]
    assert search(mode="favorites") == [dict(item, favorite=True)]
    with client.session_transaction() as session:
        session["_user_id"] = str(other)
    assert not search(mode="favorites")
    assert not search(mode="recent", q="Parish supper")
    assert client.post(URL + "/favorite", data=favorite).status_code == 404
    with client.session_transaction() as session:
        session["_user_id"] = str(owner)
    client.post(path + "/delete")
    assert not search(q="Parish supper")
    assert not search(mode="favorites")
    with app.app_context():
        assert (
            not get_db()
            .execute("select 1 from planning_library where kind='text_favorite'")
            .fetchall()
        )


def test_paged_search_and_changed_favorite(auth_client, service_factory):
    client, owner = auth_client
    for i in range(PAGE_SIZE + 1):
        service_factory(
            owner,
            300 + i,
            title="Week",
            service_date="2024-12-01",
            lesson_overrides={"lesson_1": "Genesis 1:1"},
        )
    first = client.get(URL, query_string={"q": "Gen 1:1"}).json
    assert len(first["items"]) == PAGE_SIZE
    second = client.get(
        URL, query_string={"q": "Genesis 1:1", "offset": first["next_offset"]}
    ).json
    assert second["next_offset"] is None
    assert [r["service_id"] for r in second["items"]] == [300]
    item = second["items"][0]
    data = dict(
        service_id=300,
        token=item["token"],
        favorite="1",
        fingerprint=item["fingerprint"],
    )
    assert client.post(URL + "/favorite", data=data).status_code == 200
    client.post(
        "/service/300/lesson-passage",
        data=dict(
            lesson_key="lesson_1", lesson_mode="custom", custom_passage="Ruth 1:1"
        ),
    )
    assert client.post(URL + "/favorite", data=data).status_code == 409
    assert not client.get(URL + "?mode=favorites").json["items"]
