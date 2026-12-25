"""Tests para bot_webhook.py — endpoint FastAPI para webhook de Telegram."""

from unittest.mock import AsyncMock, MagicMock

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("telegram")

from fastapi.testclient import TestClient

import informativo_raw.publisher.bot_webhook as bot_webhook


class TestWebhookApp:
    def test_health_route(self):
        routes = [r.path for r in bot_webhook.app.routes]
        assert "/health" in routes

    def test_webhook_route(self):
        routes = [r.path for r in bot_webhook.app.routes]
        assert "/webhook" in routes

    def test_app_title(self):
        assert bot_webhook.app.title == "InformativoRaw Webhook"

    def test_get_health_endpoint(self):
        client = TestClient(bot_webhook.app)
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}

    def test_post_webhook_procesa_update_valido(self, monkeypatch):
        fake_app = MagicMock()
        fake_app.bot = MagicMock()
        fake_app.process_update = AsyncMock()
        fake_update = MagicMock(update_id=123)

        monkeypatch.setattr(bot_webhook, "get_app", AsyncMock(return_value=fake_app))
        monkeypatch.setattr(bot_webhook.Update, "de_json", MagicMock(return_value=fake_update))

        payload = {
            "update_id": 123,
            "message": {
                "message_id": 1,
                "date": 1700000000,
                "chat": {"id": 42, "type": "private"},
                "text": "/start",
            },
        }
        client = TestClient(bot_webhook.app)
        resp = client.post("/webhook", json=payload)

        assert resp.status_code == 200
        fake_app.process_update.assert_awaited_once_with(fake_update)

    def test_post_webhook_json_invalido_retorna_400(self, monkeypatch):
        mock_get_app = AsyncMock()
        monkeypatch.setattr(bot_webhook, "get_app", mock_get_app)

        client = TestClient(bot_webhook.app)
        resp = client.post(
            "/webhook",
            content=b"{no-es-json",
            headers={"content-type": "application/json"},
        )

        assert resp.status_code == 400
        mock_get_app.assert_not_awaited()

    def test_post_webhook_update_none_retorna_400(self, monkeypatch):
        fake_app = MagicMock()
        fake_app.bot = MagicMock()
        fake_app.process_update = AsyncMock()

        monkeypatch.setattr(bot_webhook, "get_app", AsyncMock(return_value=fake_app))
        monkeypatch.setattr(bot_webhook.Update, "de_json", MagicMock(return_value=None))

        client = TestClient(bot_webhook.app)
        resp = client.post("/webhook", json={"invalido": True})

        assert resp.status_code == 400
        fake_app.process_update.assert_not_awaited()

    def test_post_webhook_error_process_update_retorna_200(self, monkeypatch):
        fake_app = MagicMock()
        fake_app.bot = MagicMock()
        fake_app.process_update = AsyncMock(side_effect=RuntimeError("fallo handler"))
        fake_update = MagicMock(update_id=999)

        monkeypatch.setattr(bot_webhook, "get_app", AsyncMock(return_value=fake_app))
        monkeypatch.setattr(bot_webhook.Update, "de_json", MagicMock(return_value=fake_update))

        client = TestClient(bot_webhook.app)
        resp = client.post("/webhook", json={"update_id": 999})

        assert resp.status_code == 200
        fake_app.process_update.assert_awaited_once_with(fake_update)


class TestTokenLoading:
    def test_load_token_missing_raises(self, monkeypatch):
        """Sin TELEGRAM_TOKEN, load_token() lanza RuntimeError."""
        monkeypatch.delenv("TELEGRAM_TOKEN", raising=False)
        with pytest.raises(RuntimeError, match="TELEGRAM_TOKEN no configurado"):
            bot_webhook.load_token()

    def test_load_token_from_env(self, monkeypatch):
        """TELEGRAM_TOKEN env var tiene prioridad."""
        monkeypatch.setenv("TELEGRAM_TOKEN", "env_token_abc")
        token = bot_webhook.load_token()
        assert token == "env_token_abc"


class TestGetAppAndAnnotations:
    def test_anotaciones_diferidas(self):
        assert isinstance(bot_webhook.__annotations__.get("_app_instance"), str)
        assert bot_webhook.__annotations__["_app_instance"] == "Application | None"

    def test_get_app_crea_comprobantes_dir(self, tmp_path, monkeypatch):
        import asyncio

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

