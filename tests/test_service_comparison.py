import json
from ordinarium.db import get_db
from ordinarium.service_copy import load_service_copy_source, template_configuration
from ordinarium.db import get_database_gateway

URL = "/services/compare"


def test_service_comparison(app, auth_client, service_factory, user_factory):
    client, owner = auth_client
    other = user_factory(email="other@example.com")
    for i in (501, 502):
        service_factory(owner, i, service_date="2024-12-01")
    service_factory(
        owner,
        503,
        service_date="2024-12-08",
        service_option_values={"law.form": "decalogue"},
        text_order="[69,68]",
        text_disabled="[70]",
        lesson_overrides={"gospel": "John 3:16"},
    )
    service_factory(
        owner, 504, service_date="2024-12-08", rite="Anglican Standard Text"
    )
    service_factory(other, 505, service_date="2024-12-08", title="Private service")
    with app.app_context():
        db = get_db()
        before = db.execute("select * from services").fetchall()

    assert (
        "No differences" in client.get(URL + "?service_id=501&against=service:502").text
    )
    response = client.get(URL + "?service_id=501&against=service:503")
    assert response.status_code == 200
    for result in (
        "Order and visibility",
        "Options and overrides",
        "Wording",
        "Date and seasonal changes",
        "Gospel override",
        "John 3:16",
        "Disabled",
        "Position",
    ):
        assert result in response.text, result
    assert "Private service" not in response.text

    # The page head includes a timestamped CSRF token. Compare the full workspace.
    def workspace(page):
        assert "<main" in page.text and "</main>" in page.text
        return page.text.split("<main", 1)[1].split("</main>", 1)[0]

    assert workspace(
        client.get(URL + "?service_id=501&against=service:503")
    ) == workspace(response)
    assert (
        "Anglican Standard Text"
        in client.get(URL + "?service_id=501&against=service:504").text
    )
    assert client.get(URL + "?service_id=501&against=service:505").status_code == 404
    assert client.get(URL + "?service_id=505&against=service:502").status_code == 404
    assert "no original template" in client.get(URL + "?service_id=502").text
    with app.app_context():
        assert get_db().execute("select * from services").fetchall() == before


def test_template_snapshot_and_repeated_titles(
    app, auth_client, service_factory, user_factory
):
    client, owner = auth_client
    other = user_factory(email="other@example.com")
    service_factory(owner, 701, service_date="2024-12-01")
    service_factory(owner, 702, service_date="2024-12-01")

    def add(service, title, text):
        return client.post(
            f"/service/{service}/custom-element",
            data={"title": title, "text": text, "autosave": "1"},
        ).json["custom_id"]

    first = add(701, "Notice", "Keep")
    second = add(701, "Notice", "A different text")
    add(702, "Notice", "Changed")
    assert (
        "Uncertain match"
        in client.get(URL + "?service_id=701&against=service:702").text
    )
    with app.app_context():
        db = get_db()
        source = template_configuration(
            load_service_copy_source(get_database_gateway(), 701, owner)
        )
        metadata = {
            "template_id": "abc",
            "template_name": "Weekday",
            "original": source,
            "origins": {f"custom:{i}": f"custom:{i}" for i in (first, second)},
        }
        db.execute(
            "update services set planning_metadata=? where id=701",
            (json.dumps(metadata),),
        )
        source["custom_rows"][1]["text"] = "Updated"
        for user, key in [(owner, "abc"), (other, "xyz")]:
            db.execute(
                "insert into service_templates(id,user_id,rite,name,configuration) values (?,?,?,?,?)",
                (key, user, source["service"]["rite"], "Weekday", json.dumps(source)),
            )
        db.commit()
    result = client.get(URL + "?service_id=701")
    assert "Original template · Weekday" in result.text
    assert "No differences" in result.text
    current = client.get(URL + "?service_id=701&against=template:abc")
    assert "Current template · Weekday" in current.text
    assert "Updated" in current.text
    assert "Uncertain match" not in current.text
    assert client.get(URL + "?service_id=701&against=template:xyz").status_code == 404
