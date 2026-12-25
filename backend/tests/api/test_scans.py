import pytest

from tests.conftest import BISCUIT_LABEL, FIXTURES, OATS_LABEL, register, requires_tesseract

SCANS = "/api/v1/scans"


async def create(client, headers, text=BISCUIT_LABEL, **extra):
    res = await client.post(SCANS, headers=headers, data={"text": text, **extra})
    assert res.status_code == 201, res.text
    return res.json()


async def test_create_and_read_scan(client) -> None:
    headers = await register(client)
    scan = await create(client, headers, mode="diabetes")
    assert scan["mode"] == "diabetes"
    assert scan["score"] == scan["report"]["scores"]["diabetes"]["value"]
    assert scan["title"] == "Refined Wheat Flour & Sugar"
    assert scan["source"] == "text"
    assert scan["explanation"]["source"] == "rules" and scan["explanation"]["status"] == "ready"
    assert scan["nutri_grade"] == "E"

    got = await client.get(f"{SCANS}/{scan['id']}", headers=headers)
    assert got.status_code == 200 and got.json()["id"] == scan["id"]
    usage = (await client.get("/api/v1/users/me/usage", headers=headers)).json()
    assert usage["scans_used"] == 1


async def test_default_mode_and_allergen_profile_apply(client) -> None:
    headers = await register(client)
    await client.patch(
        "/api/v1/users/me", headers=headers, json={"preferences": {"default_mode": "weight_loss", "allergens": ["soy"]}}
    )
    scan = await create(client, headers)
    assert scan["mode"] == "weight_loss"
    assert scan["report"]["allergens"]["alerts"] == ["soy"]
    assert scan["alerts"] >= 1


async def test_failed_analysis_does_not_use_quota(client) -> None:
    headers = await register(client)
    res = await client.post(SCANS, headers=headers, data={"text": "Lorem ipsum dolor sit amet, no label here."})
    assert res.status_code == 422 and res.json()["error"]["code"] == "no_label_data"
    empty = await client.post(SCANS, headers=headers, data={})
    assert empty.status_code == 422
    usage = (await client.get("/api/v1/users/me/usage", headers=headers)).json()
    assert usage["scans_used"] == 0


async def test_monthly_quota(client, settings_override) -> None:
    settings_override(FREE_MONTHLY_SCANS="2")
    headers = await register(client)
    await create(client, headers)
    await create(client, headers)
    res = await client.post(SCANS, headers=headers, data={"text": BISCUIT_LABEL})
    assert res.status_code == 402
    err = res.json()["error"]
    assert err["code"] == "quota_exceeded" and err["details"]["scans_limit"] == 2


async def test_switching_mode_rescores_from_stored_report(client) -> None:
    headers = await register(client)
    scan = await create(client, headers)
    res = await client.patch(f"{SCANS}/{scan['id']}", headers=headers, json={"mode": "diabetes", "is_favorite": True})
    body = res.json()
    assert body["mode"] == "diabetes" and body["is_favorite"] is True
    assert body["score"] == scan["report"]["scores"]["diabetes"]["value"]
    renamed = await client.patch(f"{SCANS}/{scan['id']}", headers=headers, json={"title": "Choco biscuits"})
    assert renamed.json()["title"] == "Choco biscuits"


async def test_reanalyze(client) -> None:
    headers = await register(client)
    scan = await create(client, headers)
    res = await client.post(f"{SCANS}/{scan['id']}/reanalyze", headers=headers)
    assert res.status_code == 200
    assert res.json()["score"] == scan["score"]


async def test_list_search_filter_and_pagination(client) -> None:
    headers = await register(client)
    biscuit = await create(client, headers)
    oats = await create(client, headers, text=OATS_LABEL, title="Morning oats")
    await client.patch(f"{SCANS}/{oats['id']}", headers=headers, json={"is_favorite": True})

    page = (await client.get(SCANS, headers=headers, params={"page_size": 1})).json()
    assert page["total"] == 2 and len(page["items"]) == 1 and page["items"][0]["id"] == oats["id"]

    assert [s["id"] for s in (await client.get(SCANS, headers=headers, params={"q": "oats"})).json()["items"]] == [
        oats["id"]
    ]
    favs = (await client.get(SCANS, headers=headers, params={"favorite": True})).json()["items"]
    assert [s["id"] for s in favs] == [oats["id"]]
    poor = (await client.get(SCANS, headers=headers, params={"category": "Poor"})).json()["items"]
    assert [s["id"] for s in poor] == [biscuit["id"]]
    best = (await client.get(SCANS, headers=headers, params={"sort": "score_desc"})).json()["items"]
    assert best[0]["id"] == oats["id"]
    assert best[1]["top_concern"]


async def test_scans_are_private(client) -> None:
    alice = await register(client, "alice@example.com")
    scan = await create(client, alice)
    client.cookies.clear()
    bob = await register(client, "bob@example.com")
    assert (await client.get(f"{SCANS}/{scan['id']}", headers=bob)).status_code == 404
    assert (await client.delete(f"{SCANS}/{scan['id']}", headers=bob)).status_code == 404
    assert (await client.get(SCANS, headers=bob)).json()["total"] == 0


async def test_delete(client) -> None:
    headers = await register(client)
    scan = await create(client, headers)
    assert (await client.delete(f"{SCANS}/{scan['id']}", headers=headers)).status_code == 204
    assert (await client.get(f"{SCANS}/{scan['id']}", headers=headers)).status_code == 404


async def test_stats(client) -> None:
    headers = await register(client)
    await create(client, headers)
    await create(client, headers, text=OATS_LABEL)
    stats = (await client.get(f"{SCANS}/stats", headers=headers)).json()
    assert stats["total_scans"] == 2 and stats["scans_this_month"] == 2
    assert stats["categories"]["Poor"] == 1
    assert stats["usage"]["scans_used"] == 2
    assert len(stats["recent_scores"]) == 2


async def test_csv_export_is_a_pro_feature(client) -> None:
    headers = await register(client)
    await create(client, headers)
    denied = await client.get(f"{SCANS}/export.csv", headers=headers)
    assert denied.status_code == 403 and denied.json()["error"]["code"] == "pro_required"

    await client.post("/api/v1/billing/checkout", headers=headers)  # simulated upgrade in dev/test
    res = await client.get(f"{SCANS}/export.csv", headers=headers)
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/csv")
    lines = res.text.strip().splitlines()
    assert lines[0].startswith("date,") and len(lines) == 2


async def test_rejects_bad_images(client) -> None:
    headers = await register(client)
    res = await client.post(SCANS, headers=headers, files={"image": ("label.jpg", b"not really a jpeg", "image/jpeg")})
    assert res.status_code == 422 and res.json()["error"]["code"] == "invalid_image"


async def test_rejects_oversized_images(client, settings_override) -> None:
    settings_override(MAX_UPLOAD_MB="1")
    headers = await register(client)
    big = b"\xff\xd8" + b"0" * (1024 * 1024 + 10)
    res = await client.post(SCANS, headers=headers, files={"image": ("big.jpg", big, "image/jpeg")})
    assert res.status_code == 413


@requires_tesseract
async def test_image_scan_end_to_end(client) -> None:
    headers = await register(client)
    data = (FIXTURES / "oreo_label.jpg").read_bytes()
    res = await client.post(SCANS, headers=headers, files={"image": ("oreo.jpg", data, "image/jpeg")})
    assert res.status_code == 201, res.text
    scan = res.json()
    assert scan["source"] == "image"
    assert scan["report"]["nutrition"]["per_serving"]["energy_kcal"] == 160
    assert "INGREDIENTS" in scan["raw_text"]


@pytest.mark.parametrize("bad_id", ["not-a-uuid", "00000000-0000-0000-0000-000000000000"])
async def test_unknown_scan_ids(client, bad_id) -> None:
    headers = await register(client)
    res = await client.get(f"{SCANS}/{bad_id}", headers=headers)
    assert res.status_code in (404, 422)


async def test_ai_explanation_is_generated_in_the_background(client, settings_override, monkeypatch) -> None:
    from app.analysis.models import Explanation

    settings_override(LLM_API_KEY="test-key")

    async def fake_ai(report, mode):
        return Explanation(status="ready", source="ai", summary=f"AI says hi ({mode}).", model="fake:free")

    monkeypatch.setattr("app.integrations.llm.generate_ai_explanation", fake_ai)
    headers = await register(client)
    res = await client.post(SCANS, headers=headers, data={"text": BISCUIT_LABEL})
    assert res.json()["explanation"]["status"] == "pending"  # rules shown immediately, AI follows
    scan = (await client.get(f"{SCANS}/{res.json()['id']}", headers=headers)).json()
    assert scan["explanation"]["source"] == "ai" and scan["explanation"]["summary"] == "AI says hi (general)."

    switched = await client.patch(f"{SCANS}/{scan['id']}", headers=headers, json={"mode": "diabetes"})
    assert switched.json()["explanation"]["status"] == "pending"
    again = (await client.get(f"{SCANS}/{scan['id']}", headers=headers)).json()
    assert again["explanation"]["summary"] == "AI says hi (diabetes)."


async def test_ai_failure_falls_back_to_rules(client, settings_override, monkeypatch) -> None:
    settings_override(LLM_API_KEY="test-key")

    async def broken(report, mode):
        return None

    monkeypatch.setattr("app.integrations.llm.generate_ai_explanation", broken)
    headers = await register(client)
    res = await client.post(SCANS, headers=headers, data={"text": BISCUIT_LABEL})
    scan = (await client.get(f"{SCANS}/{res.json()['id']}", headers=headers)).json()
    assert scan["explanation"]["source"] == "rules" and scan["explanation"]["status"] in ("ready", "failed")
    assert scan["explanation"]["summary"]


async def test_text_read_from_a_photo_in_the_browser_is_a_photo_scan(client) -> None:
    headers = await register(client)
    photo = await create(client, headers, source="image")
    typed = await create(client, headers)
    assert (photo["source"], typed["source"]) == ("image", "text")
    # OCR'd text is trusted slightly less than typed text.
    assert photo["report"]["confidence"]["value"] < typed["report"]["confidence"]["value"]


async def test_browser_ocr_that_found_no_text_gets_the_photo_error(client) -> None:
    headers = await register(client)
    res = await client.post(SCANS, headers=headers, data={"text": "  blur ", "source": "image"})
    assert res.status_code == 422 and res.json()["error"]["code"] == "no_text_found"
    res = await client.post(SCANS, headers=headers, data={"text": BISCUIT_LABEL, "source": "camera"})
    assert res.status_code == 422  # only "text" or "image"
