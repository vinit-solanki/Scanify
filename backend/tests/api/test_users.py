from tests.conftest import register

ME = "/api/v1/users/me"


async def test_profile_and_preferences(client) -> None:
    headers = await register(client)
    me = (await client.get(ME, headers=headers)).json()
    assert me["preferences"] == {"default_mode": "general", "allergens": [], "diet": "none"}

    res = await client.patch(
        ME,
        headers=headers,
        json={
            "full_name": "Ada L.",
            "preferences": {"default_mode": "diabetes", "allergens": ["milk"], "diet": "vegan"},
        },
    )
    assert res.status_code == 200
    assert res.json()["full_name"] == "Ada L."
    assert res.json()["preferences"]["allergens"] == ["milk"]

    bad = await client.patch(ME, headers=headers, json={"preferences": {"allergens": ["unicorn"]}})
    assert bad.status_code == 422


async def test_usage(client) -> None:
    headers = await register(client)
    usage = (await client.get(f"{ME}/usage", headers=headers)).json()
    assert usage["plan"] == "free" and usage["scans_used"] == 0 and usage["scans_limit"] == 30


async def test_change_password(client) -> None:
    headers = await register(client)
    wrong = await client.post(
        f"{ME}/password", headers=headers, json={"current_password": "nope-nope-1", "new_password": "next-pass-22"}
    )
    assert wrong.status_code == 422
    ok = await client.post(
        f"{ME}/password", headers=headers, json={"current_password": "correct-horse-9", "new_password": "next-pass-22"}
    )
    assert ok.status_code == 204
    login = await client.post("/api/v1/auth/login", json={"email": "ada@example.com", "password": "next-pass-22"})
    assert login.status_code == 200


async def test_delete_account(client) -> None:
    headers = await register(client)
    await client.post("/api/v1/scans", headers=headers, data={"text": "Ingredients: oats, salt."})
    wrong = await client.request("DELETE", ME, headers=headers, json={"password": "wrong-pass-1"})
    assert wrong.status_code == 422
    deleted = await client.request("DELETE", ME, headers=headers, json={"password": "correct-horse-9"})
    assert deleted.status_code == 204
    assert (await client.get(ME, headers=headers)).status_code == 401
    login = await client.post("/api/v1/auth/login", json={"email": "ada@example.com", "password": "correct-horse-9"})
    assert login.status_code == 401
