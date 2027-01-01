from concurrent.futures import ThreadPoolExecutor

from ordinarium import login_routes, password_reset_routes
from ordinarium.account_throttle import reserve_attempt
from ordinarium.db import get_db
from ordinarium.user_store import create_password_reset_token


def test_concurrent_reservations_cannot_exceed_account_budget(app, user_factory):
    user_id = user_factory()

    def reserve(_):
        with app.app_context():
            return reserve_attempt(user_id, "login")

    with ThreadPoolExecutor(max_workers=4) as pool:
        assert sum(pool.map(reserve, range(12))) == 5
    with app.app_context():
        db = get_db()
        before = db.execute("SELECT expires_at FROM auth_rate_windows").fetchone()[0]
        assert not reserve_attempt(user_id, "login")
        assert (
            db.execute("SELECT expires_at FROM auth_rate_windows").fetchone()[0]
            == before
        )
        db.execute("UPDATE auth_rate_windows SET expires_at=unixepoch()")
        db.commit()
        assert reserve_attempt(user_id, "login")


def test_login_throttles_across_ips_and_reset_restores_access(
    app, client, user_factory, caplog
):
    uid = user_factory(email="alice@example.org")
    user_factory(email="bob@example.org")
    for n in range(6):
        response = client.post(
            "/login",
            data={
                "email": " ALICE@example.org ",
                "password": "bad" if n < 5 else "password123",
            },
            environ_overrides={"REMOTE_ADDR": f"192.0.2.{n+1}"},
        )
        assert b"Invalid email or password" in response.data
    assert "auth_account_limited action=login" in caplog.text
    assert "alice@example.org" not in caplog.text
    with app.app_context():
        token = create_password_reset_token(uid)
    assert (
        client.post(
            f"/reset-password/{token}", data={"password": "changed123"}
        ).status_code
        == 302
    )
    assert (
        client.post(
            "/login", data={"email": "alice@example.org", "password": "changed123"}
        ).status_code
        == 302
    )
    with app.app_context():
        assert (
            get_db().execute("SELECT count(*) FROM auth_rate_windows").fetchone()[0]
            == 0
        )


def test_turnstile_rejection_precedes_account_lookup(client, monkeypatch):
    monkeypatch.setattr(login_routes, "turnstile_enabled", lambda: True)
    monkeypatch.setattr(
        login_routes, "verify_turnstile_response", lambda *a, **kw: (False, None)
    )

    def unexpected_lookup(_):
        raise AssertionError("unexpected lookup")

    monkeypatch.setattr(login_routes, "get_user_by_email", unexpected_lookup)
    response = client.post(
        "/login", data={"email": "user@example.org", "password": "wrong"}
    )
    assert b"verify" in response.data


def test_reset_budget_is_private_and_independent(
    client, user_factory, monkeypatch, caplog
):
    user_factory(email="alice@example.org")
    user_factory(email="bob@example.org")
    sent = []
    monkeypatch.setattr(
        password_reset_routes, "send_email", lambda email, *_: sent.append(email)
    )
    for n, name in enumerate(["alice", "Alice", "alice", "ALICE", "missing", "bob"]):
        response = client.post(
            "/reset-password",
            data={"email": f" {name}@example.org "},
            environ_overrides={"REMOTE_ADDR": f"192.0.2.{n+1}"},
            follow_redirects=True,
        )
        assert b"If an account exists for that email" in response.data
    assert sent == ["alice@example.org"] * 3 + ["bob@example.org"]
    assert "auth_account_limited action=reset" in caplog.text
    assert "alice@example.org" not in caplog.text


def test_storage_failure_never_grants_access_or_sends_email(
    client, user_factory, monkeypatch, caplog
):
    from ordinarium import account_throttle

    user_factory()

    def unavailable():
        raise RuntimeError("private details")

    monkeypatch.setattr(account_throttle, "get_database_gateway", unavailable)
    data = {"email": "user@example.com", "password": "password123"}
    assert b"Invalid email or password" in client.post("/login", data=data).data
    sent = []
    monkeypatch.setattr(
        password_reset_routes, "send_email", lambda *args: sent.append(args)
    )
    response = client.post("/reset-password", data=data, follow_redirects=True)
    assert b"If an account exists for that email" in response.data
    assert not sent
    assert "auth_account_limiter_unavailable" in caplog.text
    assert "private details" not in caplog.text


def test_successful_login_clears_only_login_window(app, client, user_factory):
    uid = user_factory()
    with app.app_context():
        assert reserve_attempt(uid, "reset")
        assert reserve_attempt(uid, "login")
    data = {"email": "user@example.com", "password": "password123"}
    assert client.post("/login", data=data).status_code == 302
    with app.app_context():
        rows = get_db().execute("select action from auth_rate_windows").fetchall()
        assert [row[0] for row in rows] == ["reset"]
