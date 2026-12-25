"""Tests para bot_webhook.py — endpoint FastAPI para webhook de Telegram."""

import sys
import os
from unittest.mock import patch, MagicMock


import pytest

# Verificar si fastapi está disponible
try:
    import fastapi  # noqa: F401
    HAS_FASTAPI = True
except ImportError:
    HAS_FASTAPI = False

# Solo importar bot_webhook si fastapi está disponible (evita ModuleNotFoundError
# irrecuperable antes de que skipif pueda actuar)
if HAS_FASTAPI:
    import informativo_raw.publisher.bot_webhook as bot_webhook  # noqa: F811


@pytest.mark.skipif(not HAS_FASTAPI, reason="fastapi no instalado")
class TestWebhookApp:
    def test_health_route(self):
        routes = [r.path for r in bot_webhook.app.routes]
        assert "/health" in routes

    def test_webhook_route(self):
        routes = [r.path for r in bot_webhook.app.routes]
        assert "/webhook" in routes

    def test_app_title(self):
        assert bot_webhook.app.title == "InformativoRaw Webhook"


@pytest.mark.skipif(not HAS_FASTAPI, reason="fastapi no instalado")
class TestTokenLoading:
    @patch("informativo_raw.publisher.bot_webhook.os.environ.get", return_value=None)
    def test_load_token_missing_raises(self, mock_get):
        """Sin TELEGRAM_TOKEN, load_token() lanza RuntimeError."""
        with pytest.raises(RuntimeError, match="TELEGRAM_TOKEN no configurado"):
            bot_webhook.load_token()

    @patch("informativo_raw.publisher.bot_webhook.os.environ.get", return_value="env_token_abc")
    def test_load_token_from_env(self, mock_environ):
        """TELEGRAM_TOKEN env var tiene prioridad."""
        token = bot_webhook.load_token()
        assert token == "env_token_abc"


@pytest.mark.skipif(not HAS_FASTAPI, reason="fastapi no instalado")
class TestGetAppAndAnnotations:
    def test_anotaciones_diferidas(self):
        assert isinstance(bot_webhook.__annotations__.get("_app_instance"), str)
        assert bot_webhook.__annotations__["_app_instance"] == "Application | None"

    def test_get_app_crea_comprobantes_dir(self, tmp_path, monkeypatch):
        import asyncio
        from unittest.mock import AsyncMock

        comprobantes_dir = tmp_path / "comprobantes"
        assert not comprobantes_dir.exists()

        fake_app = MagicMock()
        fake_app.initialize = AsyncMock()
        fake_builder = MagicMock()
        fake_builder.token.return_value = fake_builder
        fake_builder.request.return_value = fake_builder
        fake_builder.build.return_value = fake_app

        monkeypatch.setattr(bot_webhook, "_app_instance", None)
        monkeypatch.setattr(bot_webhook, "COMPROBANTES_DIR", str(comprobantes_dir))
        monkeypatch.setattr(bot_webhook, "init_db", MagicMock())
        monkeypatch.setattr(bot_webhook, "load_token", MagicMock(return_value="tok"))
        monkeypatch.setattr(bot_webhook.Application, "builder", MagicMock(return_value=fake_builder))

        result = asyncio.run(bot_webhook.get_app())

        assert result is fake_app
        assert comprobantes_dir.is_dir()
        fake_app.initialize.assert_awaited_once()

