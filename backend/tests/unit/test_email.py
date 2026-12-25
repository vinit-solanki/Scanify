import logging

import pytest

from app.core.config import Settings
from app.integrations import email


@pytest.mark.parametrize(("environment", "body_logged"), [("development", True), ("production", False)])
async def test_unsent_email_body_is_only_logged_outside_production(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, environment: str, body_logged: bool
) -> None:
    settings = Settings(_env_file=None, environment=environment, smtp_host=None)
    monkeypatch.setattr(email, "get_settings", lambda: settings)
    with caplog.at_level(logging.INFO, logger=email.logger.name):
        await email.send_email("ada@example.com", "Reset your password", "https://x/reset?token=SECRET123")
    assert ("SECRET123" in caplog.text) is body_logged
    assert "Reset your password" in caplog.text
