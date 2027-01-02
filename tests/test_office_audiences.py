"""Ordination is a service setting, not a ministry access grant."""

import pytest

from ordinarium.db import get_db
from ordinarium.document_editions import audiences_for
from ordinarium.offices import OFFICES, MORNING
from ordinarium.team_ministry import ministries_for
from team_helpers import shared
from test_team_ministry import switch


@pytest.mark.parametrize("rite", OFFICES)
def test_officiant_uses_existing_keys_without_relabeling_eucharist(rite):
    assert audiences_for(rite)["celebrant"] == "Officiant"
    assert ministries_for(rite)["clergy"] == "Officiant"
    assert audiences_for("Anglican Standard Text")["celebrant"] == "Celebrant"
    assert ministries_for("Renewed Ancient Text")["clergy"] == "Clergy"


def test_ministry_assignment_only_grants_officiant_view(app, auth_client, user_factory):
    client, owner = auth_client
    shared(app, owner)
    actor = user_factory(email="officiant@example.org")
    with app.app_context():
        db = get_db()
        db.execute(
            "update services set title=?,rite=? where id=911", (MORNING, MORNING)
        )
        db.commit()
    assert "Officiant view" in client.get("/service/911/team").text
    assert (
        'value="clergy">Officiant' in client.get("/team/services/911/participants").text
    )
    assert 'value="celebrant" >Officiant' in client.get("/service/911/approval").text
    data = dict(action="invite", email="officiant@example.org", ministry="clergy")
    assert client.post("/team/services/911/ministry", data=data).status_code == 302
    with app.app_context():
        invitation = (
            get_db()
            .execute(
                "select id,position from ministry_assignments where service_id=911 and user_id=?",
                (actor,),
            )
            .fetchone()
        )
        assert invitation["position"] == "Officiant"
    switch(client, actor)
    assert "Accept to see the officiant view" in client.get("/services").text
    path = "/ministry/911/clergy"
    assert client.get(path).status_code == 404
    assert (
        client.post(
            "/ministry/invitations/" + invitation["id"], data={"status": "accepted"}
        ).status_code
        == 302
    )
    assert "Officiant view" in client.get(path).text
    assert client.get("/service/911/team").status_code == 404
    assert client.get("/ministry/911/reader").status_code == 404


def test_documents_and_publication_label(auth_client, service_factory):
    client, owner = auth_client
    service_factory(owner, 355, service_date="2027-03-07", rite=MORNING)
    for path in ("documents", "publish"):
        page = client.get(f"/service/355/{path}")
        assert page.status_code == 200
        assert 'value="celebrant" selected>Officiant' in page.text
