"""Tests para save_newsletter.py — archivado de newsletters."""

import json
import os
import sys
from io import StringIO

import pytest

import informativo_raw.save_newsletter as save_newsletter


@pytest.fixture
def temp_archive(tmp_path, monkeypatch):
    """Redirige ARCHIVE_DIR a un directorio temporal en tmp_path."""
    monkeypatch.setattr(save_newsletter, "ARCHIVE_DIR", str(tmp_path / "archivo"))
    return tmp_path


class TestSaveNewsletter:
    def test_fecha_invalida(self, temp_archive, monkeypatch):
        """Fecha con formato incorrecto."""
        monkeypatch.setattr("sys.stdin", StringIO("contenido"))
        monkeypatch.setattr(sys, "argv", ["save_newsletter.py", "--tipo", "pasquin", "--fecha", "28-06-2026"])
        with pytest.raises(SystemExit):
            save_newsletter.main()

    def test_sin_stdin(self, temp_archive, monkeypatch):
        """Sin contenido en stdin."""
        monkeypatch.setattr("sys.stdin", StringIO(""))
        monkeypatch.setattr(sys, "argv", ["save_newsletter.py", "--tipo", "pasquin"])
        with pytest.raises(SystemExit):
            save_newsletter.main()

    def test_tipo_invalido(self, temp_archive, monkeypatch):
        """Tipo no válido."""
        monkeypatch.setattr(sys, "argv", ["save_newsletter.py", "--tipo", "invalido"])
        with pytest.raises(SystemExit):
            save_newsletter.main()

    def test_tipos_validos(self, temp_archive, monkeypatch):
        """Todos los tipos válidos guardan archivo y contenido esperado."""
        for tipo in ["newsletter-bip", "pasquin", "picadito"]:
            monkeypatch.setattr("sys.stdin", StringIO(f"contenido {tipo}"))
            monkeypatch.setattr(sys, "argv", ["save_newsletter.py", "--tipo", tipo, "--fecha", "2026-06-28"])
            save_newsletter.main()
            expected_path = temp_archive / "archivo" / tipo / f"2026-06-28-{tipo}.txt"
            assert expected_path.exists()
            assert expected_path.read_text().strip() == f"contenido {tipo}"

    def test_con_ids(self, temp_archive, monkeypatch):
        """Con --ids guarda metadata."""
        monkeypatch.setattr("sys.stdin", StringIO("contenido con ids"))
        monkeypatch.setattr(
            sys,
            "argv",
            ["save_newsletter.py", "--tipo", "pasquin", "--fecha", "2026-06-28", "--ids", "[1,2,3]"],
        )
        save_newsletter.main()
        meta_path = temp_archive / "archivo" / "pasquin" / "2026-06-28-pasquin.meta.json"
        assert meta_path.exists()
        meta = json.loads(meta_path.read_text())
        assert meta["articulos_ids"] == [1, 2, 3]
        assert meta["tipo"] == "pasquin"

    def test_archive_dir_apunta_a_docs_archivo(self):
        """ARCHIVE_DIR debe vivir en <PROJECT_ROOT>/docs/archivo, no dentro de src/."""
        from informativo_raw.config import PROJECT_ROOT

        expected = os.path.join(str(PROJECT_ROOT), "docs", "archivo")
        assert expected == save_newsletter.ARCHIVE_DIR
        assert os.path.join("src", "informativo_raw", "archivo") not in save_newsletter.ARCHIVE_DIR
