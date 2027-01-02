import json

from ordinarium.service_option_registry import is_valid_service_option_value
from ordinarium.service_option_rendering import apply_service_option_overrides

OPENING = "text:1283:opening"
LATER = "text:1283"
KEY = "lords_prayer.opening_form"
SHARED = "lords_prayer.form"


def test_opening_choice_applies_to_its_placement_only():
    assert not is_valid_service_option_value("Renewed Ancient Text", KEY, "traditional")
    assert not is_valid_service_option_value("Anglican Standard Text", KEY, "unknown")
    text = "*Celebrant and People together pray*\n\n- ```first```\n- ```second```"
    rows = [
        dict(token=token, title="The Lord’s Prayer", text=text)
        for token in (LATER, OPENING)
    ]
    options = {KEY: "traditional", SHARED: "contemporary"}
    later, opening = apply_service_option_overrides(rows, options)
    assert "first" in opening["text"] and "second" not in opening["text"]
    assert "second" in later["text"] and "first" not in later["text"]
    rows[1]["house_use_applied"] = True
    assert apply_service_option_overrides(rows, options)[1]["text"] == text


def test_opening_form_preview_save_and_reset(auth_client, service_factory):
    client, owner = auth_client
    sid = service_factory(
        owner,
        service_id=6012,
        rite="Anglican Standard Text",
        service_date="2027-03-07",
        text_order=json.dumps([OPENING, LATER]),
        service_option_values={SHARED: "traditional"},
    )
    path = f"/service/{sid}"
    assert (
        'data-service-option-key="lords_prayer.opening_form"' in client.get(path).text
    )

    def preview(token, patch):
        result = client.post(
            path + "/service-option-preview",
            json={"row_token": token, "option_values": patch},
        )
        assert result.status_code == 200
        return result.json["preview_html"]

    paired = preview(OPENING, {SHARED: ""})
    assert "```" not in paired and paired.count("<li>") == 2
    inherited = preview(OPENING, {})
    assert "```" not in inherited and "<pre><code>" in inherited
    assert inherited == preview(LATER, {})
    changed = preview(OPENING, {KEY: "contemporary"})
    assert changed != inherited
    assert preview(OPENING, {}) == inherited
    for value, expected in (("contemporary", changed), ("", inherited)):
        result = client.post(
            path + "/service-options", json={"option_values": {KEY: value}}
        )
        assert result.status_code == 200
        assert preview(OPENING, {}) == expected
        assert preview(LATER, {}) == inherited


def test_unavailable_placement_rejects_stale_form(auth_client, service_factory):
    client, owner = auth_client
    service_factory(
        owner, 6054, rite="Anglican Standard Text", service_date="2027-03-07"
    )
    path = "/service/6054/service-option"
    assert (
        client.post(
            path, data={"option_key": KEY, "option_value": "traditional"}
        ).status_code
        == 400
    )
    assert (
        client.post(
            path + "s", json={"option_values": {KEY: "traditional"}}
        ).status_code
        == 400
    )
