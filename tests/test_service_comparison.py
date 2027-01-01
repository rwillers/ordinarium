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
        "Sunday, December 1, 2024",
        "Sunday, December 8, 2024",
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


def test_compare_after_reviewing_a_schedule_and_reusing_a_prayer(
    app, auth_client, service_factory
):
    """Use a real scheduled template baseline and an owned past service."""
    import re

    client, owner = auth_client
    service_factory(owner, 801, service_date="2024-12-01")
    assert (
        client.post(
            "/services/templates", data={"name": "Early", "source_id": 801}
        ).status_code
        == 302
    )
    with app.app_context():
        key = (
            get_db()
            .execute("select id from service_templates where user_id=?", (owner,))
            .fetchone()[0]
        )
    page = client.post(
        "/services/schedule",
        data=dict(
            span="range",
            day="2027-03-07",
            end="2027-03-14",
            weekday=6,
            zone="America/New_York",
            time="08:00",
            location="Chapel",
            base=key,
        ),
    )

    def token(review):
        return re.search('name="ticket" value="([^"]+)"', review.text)[1]

    changed = client.post(
        "/services/review-dates",
        data=dict(ticket=token(page), location_1="Nave", refresh="1"),
    )
    assert "Nave" in changed.text and "Chapel" in changed.text
    assert (
        client.post(
            "/services/review-dates", data=dict(ticket=token(changed), confirm="1")
        ).status_code
        == 302
    )
    with app.app_context():
        service_id = (
            get_db()
            .execute(
                "select id from services where user_id=? and service_date='2027-03-14'",
                (owner,),
            )
            .fetchone()[0]
        )
    path = f"{URL}?service_id={service_id}"
    original = client.get(path)
    assert (
        "Original template · Early" in original.text
        and "No differences" in original.text
    )
    choices = client.get(
        "/services/text-library", query_string={"q": "Almighty God", "kind": "custom"}
    ).json["items"]
    prayer = next(
        r for r in choices if r["kind"] == "prayer" and r["service_id"] == 801
    )
    assert client.post(
        f"/service/{service_id}/custom-element",
        data=dict(title=prayer["title"], text=prayer["text"], autosave="1"),
    ).json["ok"]
    comparison = client.get(path)
    assert "Almighty God" in comparison.text and "No differences" not in comparison.text


def test_copied_custom_rows_keep_lineage_across_templates(
    app, auth_client, service_factory
):
    from ordinarium.planning_defaults import parish_snapshot, resolve_defaults
    from ordinarium.service_copy import REUSABLE, create_service_from_copy

    client, owner = auth_client
    day = "2099-01-04"
    service_factory(owner, 901, service_date=day)
    for text in ("First notice", "Second notice"):
        assert client.post(
            "/service/901/custom-element",
            data=dict(title="Notice", text=text, autosave=1),
        ).json["ok"]

    def copy(source, metadata=None):
        db = get_database_gateway()
        return create_service_from_copy(
            db,
            owner,
            source,
            dict(service_date=day, planning_metadata=metadata),
            REUSABLE,
        )

    def compare(service, against):
        response = client.get(
            URL, query_string=dict(service_id=service, against=against)
        )
        assert response.status_code == 200
        return response.text

    with app.app_context():
        db = get_database_gateway()
        child = copy(load_service_copy_source(db, 901, owner))
        grandchild = copy(load_service_copy_source(db, child, owner))
    assert (
        client.post(
            "/services/templates", data=dict(name="Notices", source_id=grandchild)
        ).status_code
        == 302
    )
    with app.app_context():
        db = get_database_gateway()
        template = db.fetch_one(
            "select id,rite from service_templates where user_id=?", (owner,)
        )
        key = template["id"]
        source, metadata = resolve_defaults(db, owner, template["rite"], key)
        reused = copy(source, metadata)
        published = parish_snapshot(source, key)
        assert all(
            set(row) == {"id", "title", "text"} for row in published["custom_rows"]
        )
        assert "custom_origins" not in json.dumps(published)
        for row in source["custom_rows"]:
            assert json.dumps(row["origin"]) not in json.dumps(published)
            assert json.dumps(f"custom:{row['id']}") not in json.dumps(published)
    for service in (901, child, grandchild, reused):
        assert "No differences" in compare(service, f"template:{key}")
    assert "No differences" in compare(reused, "original")
    assert "No differences" in compare(reused, "service:901")

    row = source["custom_rows"][1]
    assert client.post(
        f"/service/{grandchild}/custom-element",
        data=dict(
            custom_id=row["id"], title="Announcements", text="New wording", autosave=1
        ),
    ).json["ok"]
    for against in (f"template:{key}", f"service:{reused}"):
        result = compare(grandchild, against)
        assert "Announcements · Title" in result and "Wording" in result
        assert "Uncertain match" not in result and " · Unmatched" not in result

    # Legacy templates kept the exact copied IDs without their ancestry.
    with app.app_context():
        for row in source["custom_rows"]:
            row.pop("origin")
        db = get_db()
        db.execute(
            "update service_templates set configuration=? where id=?",
            (json.dumps(source), key),
        )
        db.commit()
        legacy = copy(source)
    for against in (f"template:{key}", f"service:{legacy}"):
        result = compare(grandchild, against)
        assert "Announcements · Title" in result
        assert "Uncertain match" not in result and " · Unmatched" not in result


def test_apply_custom_preserves_concurrent_review(app, auth_client, service_factory):
    from ordinarium.service_copy import configuration_statements
    from ordinarium.service_store import load_service_payload

    client, owner = auth_client
    for sid in (911, 912):
        service_factory(owner, sid, service_date="2099-01-04")
    custom = client.post(
        "/service/911/custom-element",
        data=dict(title="Notice", text="Gather", autosave=1),
    ).json["custom_id"]
    with app.app_context():
        db = get_database_gateway()
        source = load_service_copy_source(db, 911, owner)
        payload = load_service_payload(db, 912, owner)
        changes = configuration_statements(db, owner, source, 912, payload, ["custom"])
        # Acknowledgements can change without advancing the service revision.
        db.execute(
            "update services set planning_metadata=? where id=912",
            (
                json.dumps(
                    dict(
                        accepted_findings=["reviewed"],
                        location="Nave",
                        origins={"custom:old": "custom:stale"},
                    )
                ),
            ),
        )
        db.batch(changes)
        metadata = json.loads(load_service_payload(db, 912, owner)["planning_metadata"])
        assert metadata["location"] == "Nave"
        assert metadata["accepted_findings"] == ["reviewed"]
        assert list(metadata["origins"].values()) == [f"custom:{custom}"]
