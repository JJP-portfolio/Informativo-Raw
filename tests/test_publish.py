"""Tests para publish.py — formato, split, validación y git_push."""

import sys
import os
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "publisher"))

import pytest
import requests

from informativo_raw.publisher.publish import (
    format_date_es,
    split_message,
    validar_pasquin,
    send_telegram,
)


class TestFormatDateEs:
    def test_formato_fecha(self):
        from datetime import datetime
        dt = datetime(2026, 6, 28)
        result = format_date_es(dt)
        assert "domingo" in result
        assert "28" in result
        assert "junio" in result
        assert "2026" in result


class TestSplitMessage:
    def test_no_split(self):
        """Texto corto no se parte."""
        text = "Hola mundo"
        chunks = split_message(text, max_len=4000)
        assert len(chunks) == 1
        assert chunks[0] == "Hola mundo"

    def test_split_basico(self):
        """Texto largo se parte en chunks."""
        text = "Línea 1\n" + "a" * 2000 + "\nLínea 3\n" + "b" * 2000
        chunks = split_message(text, max_len=1000)
        assert len(chunks) >= 2

    def test_linea_muy_larga(self):
        """Línea individual > max_len se parte sola."""
        text = "a" * 5000
        chunks = split_message(text, max_len=1000)
        assert len(chunks) == 5
        assert all(len(c) <= 1000 for c in chunks)

    def test_corte_prefiere_palabra(self):
        text = "palabra " * 300
        chunks = split_message(text, max_len=100)
        assert all(len(c) <= 100 for c in chunks)
        assert all(not c.endswith(" ") for c in chunks)

    def test_no_separa_noticia_entre_partes(self):
        text = (
            "📰 INFORMATIVORAW\n\n"
            "🇦🇷 NACIONALES\n\n"
            "🔹 NOTICIA IMPORTANTE\n"
            "Copete completo de la noticia.\n\n"
            "🌐 INTERNACIONALES\n\n"
            "🔹 OTRA NOTICIA\n"
            "Otro copete completo."
        )
        chunks = split_message(text, max_len=95)
        assert len(chunks) == 2
        assert "🔹 NOTICIA IMPORTANTE\nCopete completo" in chunks[0]
        assert chunks[1].startswith("🌐 INTERNACIONALES\n\n🔹 OTRA NOTICIA")

    def test_vacio(self):
        """Texto vacío devuelve lista vacía."""
        assert split_message("") == []


class TestValidarPasquin:
    def test_formato_telegram_valido(self):
        """Pasquin Telegram válido."""
        text = "📰 INFORMATIVORAW — domingo 28 de junio de 2026\n\n🇦🇷 NACIONALES\n\n1. Título"
        assert validar_pasquin(text) is True

    def test_sin_header(self):
        """Sin header 📰 INFORMATIVORAW."""
        text = "Hola mundo"
        assert validar_pasquin(text) is False

    def test_demasiado_corto(self):
        assert validar_pasquin("corto") is False

    def test_con_seccion_valida(self):
        """Con sección INTERNACIONALES."""
        text = "📰 INFORMATIVORAW\n\n🌐 INTERNACIONALES\n\n1. Título"
        assert validar_pasquin(text) is True

    def test_con_seccion_deportes(self):
        text = "📰 INFORMATIVORAW\n\n⚽ DEPORTES\n\n1. Título"
        assert validar_pasquin(text) is True

    def test_con_seccion_clima_rechazada(self):
        """CLIMA ya no es sección válida en el primer mensaje.
        El emoji 🌤️ solo no alcanza para validar (requiere sección válida)."""
        text = "INFORMATIVORAW\n\n🌤️ CLIMA\n\n1. Título"
        assert validar_pasquin(text) is False

    def test_con_seccion_general(self):
        text = "📰 INFORMATIVORAW\n\n📌 GENERAL\n\n1. Título"
        assert validar_pasquin(text) is True

    def test_con_seccion_verificacion(self):
        text = "📰 INFORMATIVORAW\n\n🔍 VERIFICACION\n\n1. Título"
        assert validar_pasquin(text) is True


class TestSendTelegram:
    @patch("requests.post")
    def test_exito(self, mock_post):
        """send_telegram exitoso."""
        mock_post.return_value.json.return_value = {"ok": True}
        result = send_telegram("token123", "-100123", "Hola mundo")
        assert result is True

    @patch("requests.post")
    def test_error(self, mock_post):
        """send_telegram con error."""
        mock_post.return_value.json.return_value = {
            "ok": False,
            "description": "Bad Request",
        }
        result = send_telegram("token123", "-100123", "Hola mundo")
        assert result is False

    @patch("requests.post")
    def test_chunking(self, mock_post):
        """Texto largo se parte en múltiples mensajes."""
        mock_post.return_value.json.return_value = {"ok": True}
        text_lines = ["📰 INFORMATIVORAW"] + ["a" * 500] * 20
        text = "\n".join(text_lines)
        result = send_telegram("token123", "-100123", text)
        assert result is True
        assert mock_post.call_count > 1


class TestGitPush:
    @patch("informativo_raw.publisher.publish.subprocess.run")
    def test_git_push_sin_cambios(self, mock_run):
        """Sin cambios, no hace commit."""
        def side_effect(cmd, **kwargs):
            m = MagicMock()
            if "diff" in cmd:
                m.returncode = 0  # sin cambios
            else:
                m.returncode = 0
            return m
        mock_run.side_effect = side_effect

        from informativo_raw.publisher.publish import git_push
        git_push()
        calls = [c[0][0] for c in mock_run.call_args_list]
        assert any("add" in c for c in calls)
        assert any("diff" in c for c in calls)
        # No debe llamar a commit si diff es 0
        commit_calls = [c for c in calls if "commit" in c]
        assert len(commit_calls) == 0

    @patch("informativo_raw.publisher.publish.subprocess.run")
    def test_git_push_con_cambios(self, mock_run):
        """Con cambios, hace commit y push."""
        def side_effect(cmd, **kwargs):
            m = MagicMock()
            if "diff" in cmd:
                m.returncode = 1  # hay cambios
            else:
                m.returncode = 0
            return m
        mock_run.side_effect = side_effect

        from informativo_raw.publisher.publish import git_push
        git_push()
        calls = [c[0][0] for c in mock_run.call_args_list]
        assert any("commit" in c for c in calls)
        assert any("push" in c for c in calls)

    @patch("informativo_raw.publisher.publish.subprocess.run")
    def test_git_add_paths(self, mock_run):
        """git_add usa paths explícitos."""
        def side_effect(cmd, **kwargs):
            m = MagicMock()
            m.returncode = 0
            return m
        mock_run.side_effect = side_effect

        from informativo_raw.publisher.publish import git_push
        git_push()
        add_call = [c for c in mock_run.call_args_list if "add" in c[0][0]]
        assert len(add_call) > 0
        add_args = add_call[0][0][0]
        assert "docs/" in add_args
        assert "-A" not in add_args


class TestUpdateDocs:
    def test_footer_usa_repo_publico(self, tmp_path, monkeypatch):
        import informativo_raw.publisher.publish as publish_mod

        docs_dir = tmp_path / "docs"
        monkeypatch.setattr(publish_mod, "DOCS_DIR", str(docs_dir))

        index_path = publish_mod.update_docs("📰 INFORMATIVORAW\n\n🇦🇷 NACIONALES", "domingo 20/12/2026")
        html = open(index_path, encoding="utf-8").read()
        assert "https://github.com/jonathanjavierpietracci/informativo-raw-portfolio" in html

