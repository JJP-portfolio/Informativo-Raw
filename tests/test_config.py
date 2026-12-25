"""Tests para config.py — configuración global, GPU detection, rutas."""

import importlib
import os
import subprocess
from unittest.mock import MagicMock, patch

import pytest


@pytest.fixture
def config_mod():
    """Entrega informativo_raw.config recargando multimedia sin dejar mutaciones."""
    import informativo_raw.config as config
    import informativo_raw.config.multimedia as multimedia

    orig_has_gpu = config._HAS_GPU
    orig_whisper = config.WHISPER_MODEL
    orig_mm_gpu = multimedia._HAS_GPU
    orig_mm_whisper = multimedia.WHISPER_MODEL
    yield config
    config._HAS_GPU = orig_has_gpu
    config.WHISPER_MODEL = orig_whisper
    multimedia._HAS_GPU = orig_mm_gpu
    multimedia.WHISPER_MODEL = orig_mm_whisper
    multimedia._detect_gpu.cache_clear()


def _reload_config(config):
    import informativo_raw.config.multimedia as multimedia

    multimedia._detect_gpu.cache_clear()
    importlib.reload(multimedia)
    importlib.reload(config)


class TestGpuDetection:
    @patch("subprocess.run")
    def test_gpu_presente(self, mock_run, config_mod):
        """nvidia-smi exitoso → _HAS_GPU = True."""
        mock_run.return_value = MagicMock(returncode=0)
        _reload_config(config_mod)
        assert config_mod._HAS_GPU is True

    @patch("subprocess.run")
    def test_gpu_ausente(self, mock_run, config_mod):
        """nvidia-smi falla → _HAS_GPU = False."""
        mock_run.side_effect = FileNotFoundError("nvidia-smi not found")
        _reload_config(config_mod)
        assert config_mod._HAS_GPU is False

    @patch("subprocess.run")
    def test_gpu_timeout(self, mock_run, config_mod):
        """nvidia-smi timeout → _HAS_GPU = False."""
        mock_run.side_effect = subprocess.TimeoutExpired(cmd="nvidia-smi", timeout=5)
        _reload_config(config_mod)
        assert config_mod._HAS_GPU is False


class TestWhisperModel:
    @patch("subprocess.run")
    def test_gpu_turbo(self, mock_run, monkeypatch, config_mod):
        """Con GPU, WHISPER_MODEL = 'turbo'."""
        monkeypatch.delenv("WHISPER_MODEL", raising=False)
        mock_run.return_value = MagicMock(returncode=0)
        _reload_config(config_mod)
        assert config_mod.WHISPER_MODEL == "turbo"

    @patch("subprocess.run")
    def test_no_gpu_tiny(self, mock_run, monkeypatch, config_mod):
        """Sin GPU, WHISPER_MODEL = 'tiny'."""
        monkeypatch.delenv("WHISPER_MODEL", raising=False)
        mock_run.side_effect = FileNotFoundError("nvidia-smi not found")
        _reload_config(config_mod)
        assert config_mod.WHISPER_MODEL == "tiny"

    def test_env_override(self, monkeypatch, config_mod):
        """Variable de entorno WHISPER_MODEL tiene prioridad."""
        monkeypatch.setenv("WHISPER_MODEL", "medium")
        _reload_config(config_mod)
        assert config_mod.WHISPER_MODEL == "medium"


class TestConstants:
    def test_db_path_exists(self):
        """DB_PATH apunta a un archivo .db válido."""
        import informativo_raw.config as config
        assert config.DB_PATH.endswith(".db")
        assert os.path.isabs(config.DB_PATH)

    def test_user_agent_definido(self):
        import informativo_raw.config as config
        assert len(config.USER_AGENT) > 10
        assert "Mozilla" in config.USER_AGENT

    def test_timeout_positivo(self):
        import informativo_raw.config as config
        assert config.TIMEOUT > 0

    def test_max_workers_positivo(self):
        import informativo_raw.config as config
        assert config.MAX_SCRAPE_WORKERS > 0
        assert config.MAX_SCRAPE_WORKERS <= 32

    def test_tier_frequencies(self):
        import informativo_raw.config as config
        for tier, freq in config.TIER_SCRAPE_FREQUENCY.items():
            assert freq >= 1, f"{tier} debe tener frecuencia >= 1"
        assert config.TIER_SCRAPE_FREQUENCY["cables"] == 1
        assert config.TIER_SCRAPE_FREQUENCY["comunitarias"] >= 2
