"""Configuración y aislamiento hermético compartido para toda la suite."""

import os
import shutil
import socket
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock

import pytest

# ── Runtime temporal antes de cualquier import de informativo_raw ──────────
_SESSION_RUNTIME = Path(tempfile.mkdtemp(prefix="informativo-raw-tests-"))
os.environ["INFORMATIVO_RAW_RUNTIME_DIR"] = str(_SESSION_RUNTIME)

FIXED_NOW = datetime(2026, 12, 20, 12, 0, 0)


def pytest_sessionfinish(session, exitstatus):
    """Limpia el directorio runtime temporal creado para la sesión."""
    shutil.rmtree(_SESSION_RUNTIME, ignore_errors=True)


@pytest.fixture(autouse=True)
def _block_network(monkeypatch):
    """Impide que cualquier test salga a la red real."""
    orig_connect = socket.socket.connect
    orig_connect_ex = socket.socket.connect_ex

    def _guarded_connect(self, address):
        if self.family != socket.AF_UNIX:
            raise RuntimeError(f"Test intentó salir a la red: {address!r}")
        return orig_connect(self, address)

    def _guarded_connect_ex(self, address):
        if self.family != socket.AF_UNIX:
            raise RuntimeError(f"Test intentó salir a la red: {address!r}")
        return orig_connect_ex(self, address)

    monkeypatch.setattr(socket.socket, "connect", _guarded_connect)
    monkeypatch.setattr(socket.socket, "connect_ex", _guarded_connect_ex)


@pytest.fixture(autouse=True)
def _restore_globals():
    """Restaura estado global mutable entre tests para evitar fugas de orden."""
    base_mod = sys.modules.get("informativo_raw.sources.base")
    filter_mod = sys.modules.get("informativo_raw.filter_engine")
    fx_mod = sys.modules.get("informativo_raw.publisher.fxtwitter")
    geo_mod = sys.modules.get("informativo_raw.classifier.geo")

    saved_registry = dict(base_mod._source_registry) if base_mod else None
    saved_backoff = {k: dict(v) for k, v in base_mod._backoff_state.items()} if base_mod else None
    saved_keywords = filter_mod._KEYWORDS_CACHE if filter_mod else None
    saved_tweets = dict(fx_mod._tweet_cache) if fx_mod else None
    saved_geo_cache = geo_mod._LOOKUP_CACHE if geo_mod else None

    yield

    base_mod = sys.modules.get("informativo_raw.sources.base")
    if base_mod is not None:
        if saved_registry is not None:
            base_mod._source_registry.clear()
            base_mod._source_registry.update(saved_registry)
        if saved_backoff is not None:
            base_mod._backoff_state.clear()
            base_mod._backoff_state.update(saved_backoff)

    filter_mod = sys.modules.get("informativo_raw.filter_engine")
    if filter_mod is not None:
        filter_mod._KEYWORDS_CACHE = saved_keywords

    fx_mod = sys.modules.get("informativo_raw.publisher.fxtwitter")
    if fx_mod is not None:
        if saved_tweets is not None:
            fx_mod._tweet_cache.clear()
            fx_mod._tweet_cache.update(saved_tweets)
        else:
            fx_mod._tweet_cache.clear()

    geo_mod = sys.modules.get("informativo_raw.classifier.geo")
    if geo_mod is not None:
        geo_mod._LOOKUP_CACHE = saved_geo_cache


@pytest.fixture
def fixed_now() -> datetime:
    """Reloj determinista de referencia para tests."""
    return FIXED_NOW


@pytest.fixture
def temp_store(tmp_path):
    """SqliteStore real aislado en tmp_path."""
    from informativo_raw.storage.sqlite_store import SqliteStore

    return SqliteStore(str(tmp_path / "test.db"))


@pytest.fixture
def make_article():
    """Factory de diccionarios de artículos con defaults deterministas."""
    counter = {"n": 0}

    def _build(**overrides) -> dict:
        counter["n"] += 1
        idx = counter["n"]
        data = {
            "id": idx,
            "source": "NA",
            "title": f"Titular de prueba {idx} sobre economía regional",
            "url": f"https://ejemplo.test/nota-{idx}",
            "preview": "Resumen informativo con datos concretos para validar el flujo editorial.",
            "category": "NACIONALES",
            "scraped_at": FIXED_NOW.strftime("%Y-%m-%d %H:%M:%S"),
        }
        data.update(overrides)
        return data

    return _build


@pytest.fixture
def make_response():
    """Factory de respuestas HTTP compatibles con requests.Response."""
    import json as _json

    def _build(
        text: str = "",
        *,
        content: bytes | None = None,
        json_data=None,
        status_code: int = 200,
        headers: dict[str, str] | None = None,
        encoding: str | None = "utf-8",
        apparent_encoding: str | None = "utf-8",
        url: str = "https://ejemplo.test/",
    ):
        resp = MagicMock()
        resp.status_code = status_code
        resp.ok = 200 <= status_code < 400
        resp.url = url
        resp.headers = dict(headers or {})
        resp.encoding = encoding
        resp.apparent_encoding = apparent_encoding
        if json_data is not None:
            raw = _json.dumps(json_data).encode("utf-8")
            resp.content = raw if content is None else content
            resp.text = text or raw.decode("utf-8")
            resp.json.return_value = json_data
        else:
            raw = content if content is not None else text.encode("utf-8")
            resp.content = raw
            resp.text = text if text else raw.decode("utf-8", errors="replace")
            resp.json.side_effect = ValueError("No JSON body")

        def _raise_for_status():
            if status_code >= 400:
                import requests

                raise requests.HTTPError(f"HTTP {status_code}", response=resp)

        resp.raise_for_status.side_effect = _raise_for_status
        return resp

    return _build
