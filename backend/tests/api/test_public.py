from tests.conftest import BISCUIT_LABEL


async def test_health_and_root(client) -> None:
    res = await client.get("/api/v1/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] in ("ok", "degraded")
    assert body["database"] is True
    assert (await client.get("/health")).status_code == 200
    assert "x-request-id" in (await client.get("/")).headers


async def test_meta_describes_features_and_plans(client) -> None:
    body = (await client.get("/api/v1/meta")).json()
    assert {m["id"] for m in body["modes"]} == {"general", "diabetes", "weight_loss"}
    assert {p["id"] for p in body["plans"]} == {"free", "pro"}
    assert body["features"]["ai_explanations"] is False
    assert len(body["allergens"]) == 14


async def test_demo_analyze_without_account(client) -> None:
    res = await client.post("/api/v1/demo/analyze", data={"text": BISCUIT_LABEL, "mode": "weight_loss"})
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["report"]["mode"] == "weight_loss"
    assert set(body["report"]["scores"]) == {"general", "diabetes", "weight_loss"}
    assert body["explanation"]["source"] == "rules"
    assert body["explanation"]["status"] == "ready"


async def test_demo_rejects_text_without_label_data(client) -> None:
    res = await client.post("/api/v1/demo/analyze", data={"text": "Hello there, this is not a food label."})
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "no_label_data"


async def test_demo_requires_input(client) -> None:
    res = await client.post("/api/v1/demo/analyze", data={"mode": "general"})
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "empty_input"


async def test_demo_is_rate_limited_per_ip(client, settings_override) -> None:
    settings_override(PUBLIC_DEMO_SCANS_PER_HOUR="2")
    for _ in range(2):
        assert (await client.post("/api/v1/demo/analyze", data={"text": BISCUIT_LABEL})).status_code == 200
    res = await client.post("/api/v1/demo/analyze", data={"text": BISCUIT_LABEL})
    assert res.status_code == 429
    assert res.json()["error"]["code"] == "rate_limited"
    assert int(res.headers["retry-after"]) > 0


async def test_unknown_route_uses_error_envelope(client) -> None:
    res = await client.get("/api/v1/nope")
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "not_found"
    assert res.json()["request_id"]


async def test_password_reset_flag_is_false_only_in_production_without_smtp(client, settings_override) -> None:
    res = await client.get("/api/v1/meta")
    assert res.json()["features"]["password_reset_email"] is True  # dev: link goes to the console

    settings_override(ENVIRONMENT="production")
    res = await client.get("/api/v1/meta")
    assert res.json()["features"]["password_reset_email"] is False

    settings_override(SMTP_HOST="smtp.example.com")
    res = await client.get("/api/v1/meta")
    assert res.json()["features"]["password_reset_email"] is True


async def test_demo_accepts_text_read_from_a_photo(client) -> None:
    photo = await client.post("/api/v1/demo/analyze", data={"text": BISCUIT_LABEL, "source": "image"})
    typed = await client.post("/api/v1/demo/analyze", data={"text": BISCUIT_LABEL})
    assert photo.status_code == typed.status_code == 200, photo.text
    assert photo.json()["report"]["confidence"]["value"] < typed.json()["report"]["confidence"]["value"]
