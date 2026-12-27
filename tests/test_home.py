from datetime import date
from io import BytesIO
from zipfile import ZipFile

import pytest

from ordinarium import page_routes, text_routes
from ordinarium.db import get_db


@pytest.fixture
def advent(monkeypatch):
    class Saturday(date):
        @classmethod
        def today(cls):
            return cls(2026, 12, 12)

    monkeypatch.setattr(page_routes, "date", Saturday)
    monkeypatch.setattr(text_routes, "date", Saturday)


def test_public_sunday_and_sample(client, app, advent, monkeypatch):
    home = client.get("/").get_data(as_text=True)
    assert "The Third Sunday in Advent" in home
    assert "Year B" in home
    assert "O Lord Jesus Christ, you sent" in home
    assert 'href="/sample"' in home
    assert "Looking ahead" not in home
    with app.app_context():
        initial = get_db().execute("select count(*) from services").fetchone()[0]
    sample = client.get("/sample").get_data(as_text=True)
    assert "The Third Sunday in Advent" in sample
    assert "Renewed Ancient Text" in sample
    assert "The Acclamation" in sample
    assert "Plan a service" in sample
    assert "Export sample service" not in sample

    def reject_export(*args, **kwargs):
        pytest.fail("Signed-out requests must not start sample exports")

    monkeypatch.setattr(text_routes, "_export_service", reject_export)
    for path in ("/sample.pdf", "/sample.docx"):
        assert path not in home
        assert path not in sample
        response = client.get(path)
        assert response.status_code == 302
        assert response.location.startswith("/login?")
    with app.app_context():
        assert (
            get_db().execute("select count(*) from services").fetchone()[0] == initial
        )


def test_signed_in_sample_exports(auth_client, app, advent, monkeypatch):
    client, _ = auth_client
    with app.app_context():
        initial = get_db().execute("select count(*) from services").fetchone()[0]
    for path in ("/", "/sample"):
        page = client.get(path).get_data(as_text=True)
        assert 'href="/sample.pdf"' in page
        assert 'href="/sample.docx"' in page
    docx = client.get("/sample.docx")
    with ZipFile(BytesIO(docx.data)) as document:
        assert b"The Third Sunday in Advent" in document.read("word/document.xml")

    def render_pdf(html):
        assert "The Third Sunday in Advent" in html
        return b"%PDF-sample"

    monkeypatch.setattr(text_routes, "_render_pdf_export", render_pdf)
    assert client.get("/sample.pdf").data == b"%PDF-sample"
    with app.app_context():
        assert (
            get_db().execute("select count(*) from services").fetchone()[0] == initial
        )


def test_first_run_and_returning_with_past_services(
    auth_client, service_factory, advent
):
    client, uid = auth_client
    first = client.get("/").get_data(as_text=True)
    assert "Plan your first service" in first
    assert "date=2026-12-13" in first
    assert "mode=multiple" in first
    assert "mode=copy" not in first
    assert "Prayers for Advent" in first
    service_factory(uid, service_id=1010, service_date="2026-12-06")
    returning = client.get("/").get_data(as_text=True)
    assert "Plan your first service" not in returning
    assert "Copy a past service" in returning
    assert "mode=copy" in returning


def test_sunday_group_and_lookahead(auth_client, service_factory, user_factory, advent):
    client, uid = auth_client
    for i in range(4):
        service_factory(uid, service_id=1100 + i, service_date="2026-12-13")
    service_factory(uid, service_id=1200, service_date="2026-12-25")
    other = user_factory(email="other@example.com")
    service_factory(other, service_id=1201, service_date="2026-12-20")
    body = client.get("/").get_data(as_text=True)
    assert body.count('class="home-service-actions"') == 4
    assert "Plan this Sunday" not in body
    assert "date=2026-12-25" not in body
    assert "/service/1201/" not in body
    assert "date=2026-12-20" in body
    assert "date=2027-01-06" in body


def test_sunday_today(auth_client, service_factory, monkeypatch):
    class Sunday(date):
        @classmethod
        def today(cls):
            return cls(2026, 12, 13)

    monkeypatch.setattr(page_routes, "date", Sunday)
    client, uid = auth_client
    service_factory(uid, service_id=1300, service_date="2026-12-13")
    body = client.get("/").get_data(as_text=True)
    assert "Today ·" in body
    assert 'href="/service/1300/view" class="button primary-action"' in body


def test_service_before_sunday_is_first(auth_client, service_factory, advent):
    client, uid = auth_client
    service_factory(uid, service_id=1301, service_date="2026-12-12")
    body = client.get("/").get_data(as_text=True)
    assert body.index("/service/1301/view") < body.index("Plan this Sunday")
