"""Tests guardianes del aislamiento hermético de la suite."""

import socket
from pathlib import Path

import pytest

from informativo_raw.config import DB_PATH, PROJECT_ROOT, RUNTIME_DIR
from informativo_raw.source_policy import CONFIDENCE_CACHE_PATH


def test_runtime_paths_aislados_del_repo():
    real_runtime = (PROJECT_ROOT / "runtime").resolve()
    assert not Path(RUNTIME_DIR).resolve().is_relative_to(real_runtime)
    assert not Path(DB_PATH).resolve().is_relative_to(real_runtime)
    assert not Path(CONFIDENCE_CACHE_PATH).resolve().is_relative_to(real_runtime)


def test_red_real_bloqueada():
    with (
        socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock,
        pytest.raises(RuntimeError, match="red"),
    ):
        sock.connect(("93.184.216.34", 80))
