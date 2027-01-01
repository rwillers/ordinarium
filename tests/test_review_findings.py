from ordinarium.review_findings import findings
from ordinarium.service_store import load_service_for_text
from ordinarium.text_rendering import build_rendered_ordinaries

RITE = "Renewed Ancient Text"


def test_legacy_and_complete_services(app, auth_client, service_factory):
    _, owner = auth_client
    for sid, day, rite in (
        (351, None, RITE),
        (352, "2027-03-07", RITE),
        (353, "2027-03-07", "Anglican Standard Text"),
    ):
        service_factory(owner, sid, service_date=day, rite=rite)
        with app.test_request_context():
            service, data = load_service_for_text(sid, owner)
            rows = build_rendered_ordinaries(
                sid, service, data, user_id=owner, stable_choices=True
            )
            assert any(row["title"] == "The Sermon" for row in rows)
            assert bool(findings(service, data, rows, "share")) == (day is None)


def test_required_content_and_incompatible_choices(app):
    service = dict(
        rite=RITE,
        service_date="2027-03-07",
        text_disabled='["text:71","text:72","custom:4"]',
    )
    rows = [
        dict(token="custom:1", type="custom", title="The Sermon", text="  "),
        dict(
            token="custom:2",
            type="custom",
            title="Welcome",
            text="Welcome {{ person }}",
        ),
        dict(token="text:74", title="Collect", text="[[Collect of the Day]]"),
        dict(
            token="text:75",
            detailed_title="The Lessons (1)",
            text="A reading from *Error: No first lesson found.*",
        ),
        dict(token="text:80", title="The Nicene Creed", text="We believe."),
        dict(token="text:81", title="The Prayers of the People", text="Lord, hear us."),
    ]
    data = {
        "service_option_values": {
            "prayers.ast.profile": "american",
            "creed.form": ["unknown"],
        }
    }
    with app.app_context():
        issues = findings(service, data, rows, "pdf")
    assert "The Kyrie" in issues[-2]["message"]
    assert [issue["key"] for issue in issues if issue["kind"] == "block"] == [
        "custom:1",
        "custom:2",
        "text:74",
        "lesson_1",
        "text:81",
        "text:80",
    ]
    assert [issue["key"] for issue in issues if issue["kind"] == "warning"] == [
        "text:71",
        "custom:4",
    ]
    assert findings(service, data, [], "share")[0]["kind"] == "block"


def test_reading_fallback_and_omission():
    rows = [
        dict(token="text:78", detailed_title="The Lessons (Gospel)", text="John 3:16")
    ]
    gospel = dict(mode="custom", display="full", source="WEB", citation="John 3:16")
    readings = {"gospel": gospel, "psalm:2": {"mode": "omit"}}
    data = {"lesson_overrides": {"_readings": readings}}
    for destination in ("owner", "word", "pdf", "share", "pco"):
        assert not findings({}, data, rows, destination)
    gospel["citation"] = "John 3:16a"
    (issue,) = findings({}, data, rows, "word")
    assert issue["kind"] == "warning" and issue["key"] == "gospel"
    assert "John 3:16a" in issue["message"]
    assert not findings({}, data, rows, "pco")
    gospel["citation"] = " "
    assert findings({}, data, rows, "pco")[0]["kind"] == "block"


def test_missing_replacement_never_passes_as_default(app):
    with app.app_context():
        issues = findings(
            {"rite": RITE},
            {"proper_overrides": {"collect_of_the_day": 999999}},
            [
                dict(
                    token="text:74",
                    title="The Collect of the Day",
                    text="Default collect",
                )
            ],
            "pdf",
        )
    assert issues[0]["kind"] == "block" and issues[0]["key"] == "text:74"
