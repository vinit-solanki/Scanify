from tests.conftest import register

BILLING = "/api/v1/billing"


async def test_simulated_upgrade_and_downgrade(client) -> None:
    headers = await register(client)
    sub = (await client.get(f"{BILLING}/subscription", headers=headers)).json()
    assert sub["plan"] == "free" and sub["billing_mode"] == "simulated"

    checkout = await client.post(f"{BILLING}/checkout", headers=headers)
    assert checkout.status_code == 200 and "simulated=1" in checkout.json()["url"]
    sub = (await client.get(f"{BILLING}/subscription", headers=headers)).json()
    assert sub["plan"] == "pro" and sub["usage"]["scans_limit"] == 1000

    portal = await client.post(f"{BILLING}/portal", headers=headers)
    assert portal.status_code == 200
    assert (await client.get(f"{BILLING}/subscription", headers=headers)).json()["plan"] == "free"


async def test_webhook_without_stripe_is_refused(client) -> None:
    res = await client.post(f"{BILLING}/webhook", content=b"{}", headers={"stripe-signature": "t=1,v1=x"})
    assert res.status_code == 503
