import re

from tests.conftest import register

AUTH = "/api/v1/auth"


async def test_register_returns_session_and_cookie(client) -> None:
    res = await client.post(
        f"{AUTH}/register", json={"email": "Ada@Example.com", "password": "correct-horse-9", "full_name": "Ada"}
    )
    assert res.status_code == 201
    body = res.json()
    assert body["user"]["email"] == "ada@example.com"
    assert body["user"]["plan"] == "free"
    cookie = res.headers["set-cookie"]
    assert "scanify_refresh=" in cookie and "HttpOnly" in cookie and "Path=/api/v1/auth" in cookie


async def test_register_validation(client) -> None:
    await register(client)
    dup = await client.post(f"{AUTH}/register", json={"email": "ada@example.com", "password": "another-pass-1"})
    assert dup.status_code == 409 and dup.json()["error"]["code"] == "email_taken"
    weak = await client.post(f"{AUTH}/register", json={"email": "bob@example.com", "password": "12345678"})
    assert weak.status_code == 422
    bad_email = await client.post(f"{AUTH}/register", json={"email": "nope", "password": "correct-horse-9"})
    assert bad_email.status_code == 422


async def test_login(client) -> None:
    await register(client)
    wrong = await client.post(f"{AUTH}/login", json={"email": "ada@example.com", "password": "wrong-password-1"})
    assert wrong.status_code == 401 and wrong.json()["error"]["code"] == "invalid_credentials"
    unknown = await client.post(f"{AUTH}/login", json={"email": "who@example.com", "password": "wrong-password-1"})
    assert unknown.status_code == 401
    ok = await client.post(f"{AUTH}/login", json={"email": "ADA@example.com", "password": "correct-horse-9"})
    assert ok.status_code == 200 and ok.json()["access_token"]


async def test_login_is_rate_limited(client, settings_override) -> None:
    settings_override(LOGIN_ATTEMPTS_PER_MINUTE="3")
    for _ in range(3):
        await client.post(f"{AUTH}/login", json={"email": "x@example.com", "password": "whatever-123"})
    res = await client.post(f"{AUTH}/login", json={"email": "x@example.com", "password": "whatever-123"})
    assert res.status_code == 429


async def test_protected_routes_need_a_valid_token(client) -> None:
    assert (await client.get("/api/v1/users/me")).status_code == 401
    res = await client.get("/api/v1/users/me", headers={"Authorization": "Bearer not-a-jwt"})
    assert res.status_code == 401


async def test_refresh_rotates_and_detects_reuse(client, monkeypatch) -> None:
    monkeypatch.setattr("app.services.auth.REFRESH_REUSE_GRACE_SECONDS", 0)
    await register(client)
    old_cookie = client.cookies.get("scanify_refresh")
    first = await client.post(f"{AUTH}/refresh")
    assert first.status_code == 200
    new_cookie = client.cookies.get("scanify_refresh")
    assert new_cookie and new_cookie != old_cookie

    # Replaying the rotated token (as a thief would) kills the whole session family.
    client.cookies.clear()
    client.cookies.set("scanify_refresh", old_cookie, path="/api/v1/auth")
    replay = await client.post(f"{AUTH}/refresh")
    assert replay.status_code == 401
    client.cookies.clear()
    client.cookies.set("scanify_refresh", new_cookie, path="/api/v1/auth")
    assert (await client.post(f"{AUTH}/refresh")).status_code == 401


async def test_concurrent_refresh_from_two_tabs_is_not_treated_as_theft(client) -> None:
    await register(client)
    old_cookie = client.cookies.get("scanify_refresh")
    assert (await client.post(f"{AUTH}/refresh")).status_code == 200  # tab A
    new_cookie = client.cookies.get("scanify_refresh")

    client.cookies.clear()
    client.cookies.set("scanify_refresh", old_cookie, path="/api/v1/auth")
    race = await client.post(f"{AUTH}/refresh")  # tab B, sent with the pre-rotation cookie
    assert race.status_code == 401 and race.json()["error"]["code"] == "session_rotated"
    assert "scanify_refresh" not in race.headers.get("set-cookie", "")  # must not wipe tab A's new cookie

    client.cookies.clear()
    client.cookies.set("scanify_refresh", new_cookie, path="/api/v1/auth")
    assert (await client.post(f"{AUTH}/refresh")).status_code == 200  # the session survives


async def test_refresh_without_cookie(client) -> None:
    res = await client.post(f"{AUTH}/refresh")
    assert res.status_code == 401 and res.json()["error"]["code"] == "no_session"


async def test_logout_revokes_refresh_token(client) -> None:
    await register(client)
    token = client.cookies.get("scanify_refresh")
    assert (await client.post(f"{AUTH}/logout")).status_code == 204
    client.cookies.set("scanify_refresh", token, path="/api/v1/auth")
    assert (await client.post(f"{AUTH}/refresh")).status_code == 401


async def test_password_reset_flow(client, outbox) -> None:
    await register(client)
    res = await client.post(f"{AUTH}/password/forgot", json={"email": "ada@example.com"})
    assert res.status_code == 202
    # No account enumeration: unknown emails get the same answer and no email.
    res2 = await client.post(f"{AUTH}/password/forgot", json={"email": "ghost@example.com"})
    assert res2.status_code == 202 and res2.json() == res.json()
    assert len(outbox) == 1 and outbox[0]["to"] == "ada@example.com"

    token = re.search(r"token=([\w\-]+)", outbox[0]["text"]).group(1)
    done = await client.post(f"{AUTH}/password/reset", json={"token": token, "password": "brand-new-pass-2"})
    assert done.status_code == 200
    again = await client.post(f"{AUTH}/password/reset", json={"token": token, "password": "brand-new-pass-3"})
    assert again.status_code == 422 and again.json()["error"]["code"] == "reset_token_invalid"

    # Existing sessions are signed out; the new password works.
    assert (await client.post(f"{AUTH}/refresh")).status_code == 401
    login = await client.post(f"{AUTH}/login", json={"email": "ada@example.com", "password": "brand-new-pass-2"})
    assert login.status_code == 200
