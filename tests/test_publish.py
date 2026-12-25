"""Tests para publish.py — formato, split, validación y git_push."""

import sys
from unittest.mock import patch, MagicMock


import pytest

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
        text = "📰 INFORMATIVORAW\n\n🌤️ CLIMA\n\n1. Título"
        assert validar_pasquin(text) is False

    def test_con_seccion_general(self):
        text = "📰 INFORMATIVORAW\n\n📰 GENERAL\n\n1. Título"
        assert validar_pasquin(text) is True

    def test_header_sin_secciones_rechazado(self):
        text = "📰 INFORMATIVORAW\n\nSin secciones con emoji\n\nSolo texto"
        assert validar_pasquin(text) is False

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
        with open(index_path, encoding="utf-8") as f:
            html = f.read()
        assert "https://github.com/jonathanjavierpietracci/informativo-raw-portfolio" in html

    def test_escapa_html(self, tmp_path, monkeypatch):
        import informativo_raw.publisher.publish as publish_mod

        docs_dir = tmp_path / "docs"
        monkeypatch.setattr(publish_mod, "DOCS_DIR", str(docs_dir))

        index_path = publish_mod.update_docs(
            "<script>alert(1)</script>",
            "<script>fecha</script>",
        )
        with open(index_path, encoding="utf-8") as f:
            html = f.read()
        assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
        assert "&lt;script&gt;fecha&lt;/script&gt;" in html
        assert "<script>" not in html


class TestMainHitlGate:
    def _setup_paths(self, tmp_path, monkeypatch, pasquin, segundo="Clima y cierre", cierre="legacy"):
        import informativo_raw.publisher.publish as publish_mod

        borrador = tmp_path / "borrador.txt"
        segundo_path = tmp_path / "segundo_mensaje.txt"
        cierre_path = tmp_path / "cierre.txt"
        borrador.write_text(pasquin, encoding="utf-8")
        segundo_path.write_text(segundo, encoding="utf-8")
        cierre_path.write_text(cierre, encoding="utf-8")

        monkeypatch.setattr(publish_mod, "BORRADOR_PATH", str(borrador))
        monkeypatch.setattr(publish_mod, "SEGUNDO_MENSAJE_PATH", str(segundo_path))
        monkeypatch.setattr(publish_mod, "CIERRE_PATH", str(cierre_path))
        monkeypatch.setattr(publish_mod, "DB_PATH", tmp_path / "test.db")
        monkeypatch.setattr(sys, "argv", ["publish.py"])
        return publish_mod, borrador, segundo_path, cierre_path

    def test_bloqueado_sin_autorizacion_no_envia_ni_toca_archivos(self, tmp_path, monkeypatch):
        pasquin = "📰 INFORMATIVORAW\n\n🇦🇷 NACIONALES\n\n🔹 TITULO"
        publish_mod, borrador, segundo_path, cierre_path = self._setup_paths(
            tmp_path, monkeypatch, pasquin, segundo="Clima y cierre", cierre="legacy",
        )
        mock_store = MagicMock()
        mock_store.authorize_publish.return_value = None

        with (
            patch.object(publish_mod, "HitlStore", return_value=mock_store),
            patch.object(publish_mod, "load_token", return_value="tok") as mock_token,
            patch.object(publish_mod, "load_chat_id", return_value="-100") as mock_chat,
            patch.object(publish_mod, "send_telegram", return_value=True) as mock_send,
            patch.object(publish_mod, "archive_pasquin") as mock_archive,
            patch.object(publish_mod, "update_docs") as mock_docs,
            patch.object(publish_mod, "update_archive_index") as mock_idx,
            patch.object(publish_mod, "git_push") as mock_git,
            pytest.raises(SystemExit) as exc,
        ):
            publish_mod.main()

        assert exc.value.code == 1
        mock_store.authorize_publish.assert_called_once_with(pasquin, "Clima y cierre")
        assert mock_send.call_count == 0
        assert mock_token.call_count == 0
        assert mock_chat.call_count == 0
        mock_archive.assert_not_called()
        mock_docs.assert_not_called()
        mock_idx.assert_not_called()
        mock_git.assert_not_called()
        assert borrador.read_text(encoding="utf-8") == pasquin
        assert segundo_path.read_text(encoding="utf-8") == "Clima y cierre"
        assert cierre_path.read_text(encoding="utf-8") == "legacy"

    def test_autorizado_envia_dos_mensajes_y_marca_publicado(self, tmp_path, monkeypatch):
        pasquin = "📰 INFORMATIVORAW\n\n🇦🇷 NACIONALES\n\n🔹 TITULO"
        publish_mod, borrador, segundo_path, cierre_path = self._setup_paths(
            tmp_path, monkeypatch, pasquin, segundo="Clima y cierre", cierre="legacy",
        )
        mock_store = MagicMock()
        mock_store.authorize_publish.return_value = {"run_id": 42}

        with (
            patch.object(publish_mod, "HitlStore", return_value=mock_store),
            patch.object(publish_mod, "load_token", return_value="tok"),
            patch.object(publish_mod, "load_chat_id", return_value="-100"),
            patch.object(publish_mod, "send_telegram", return_value=True) as mock_send,
            patch.object(publish_mod, "archive_pasquin") as mock_archive,
            patch.object(publish_mod, "update_docs") as mock_docs,
            patch.object(publish_mod, "update_archive_index") as mock_idx,
            patch.object(publish_mod, "git_push") as mock_git,
        ):
            publish_mod.main()

        mock_store.authorize_publish.assert_called_once_with(pasquin, "Clima y cierre")
        assert mock_send.call_count == 2
        assert mock_send.call_args_list[0].args == ("tok", "-100", pasquin)
        assert mock_send.call_args_list[1].args == ("tok", "-100", "Clima y cierre")
        mock_archive.assert_called_once()
        mock_docs.assert_called_once()
        mock_idx.assert_called_once()
        mock_git.assert_called_once()
        mock_store.mark_published.assert_called_once_with(42)
        assert borrador.read_text(encoding="utf-8") == ""
        assert segundo_path.read_text(encoding="utf-8") == ""
        assert cierre_path.read_text(encoding="utf-8") == ""


class TestPublishHelpers:
    def test_load_token_y_chat_id(self, tmp_path, monkeypatch):
        from informativo_raw.publisher import publish as publish_mod

        chat_file = tmp_path / "chat_id.txt"
        monkeypatch.setattr(publish_mod, "CHAT_ID_PATH", str(chat_file))
        monkeypatch.setenv("TELEGRAM_TOKEN", "tok-123")
        assert publish_mod.load_token() == "tok-123"

        monkeypatch.delenv("TELEGRAM_TOKEN", raising=False)
        monkeypatch.setattr("informativo_raw.publisher.publish.read_telegram_token", lambda: None)
        with pytest.raises(SystemExit) as exc:
            publish_mod.load_token()
        assert exc.value.code == 1

        monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
        publish_mod.save_chat_id(" -100999 ")
        assert publish_mod.load_chat_id() == "-100999"

    def test_archive_y_update_archive_index(self, tmp_path, monkeypatch):
        from pathlib import Path
        from informativo_raw.publisher import publish as publish_mod

        archivo_dir = tmp_path / "archivo"
        monkeypatch.setattr(publish_mod, "ARCHIVO_DIR", str(archivo_dir))
        saved = Path(publish_mod.archive_pasquin("Contenido archivado", "domingo, 20 de diciembre de 2026"))
        assert saved.exists()
        assert saved.read_text(encoding="utf-8") == "Contenido archivado"

        publish_mod.update_archive_index()
        idx_html = (archivo_dir / "index.html").read_text(encoding="utf-8")
        assert saved.name in idx_html

    def test_git_push_sin_cambios_y_con_cambios(self, tmp_path, monkeypatch):
        import subprocess
        from informativo_raw.publisher import publish as publish_mod

        monkeypatch.setattr(publish_mod, "REPO_DIR", str(tmp_path))

        # returncode 0 en git diff --cached --quiet → sin cambios nuevos
        with patch.object(
            publish_mod.subprocess,
            "run",
            side_effect=[MagicMock(returncode=0), MagicMock(returncode=0)],
        ) as mock_run:
            publish_mod.git_push()
        assert mock_run.call_count == 2

        # returncode 1 → commit + push con timeout=30
        with patch.object(
            publish_mod.subprocess,
            "run",
            side_effect=[
                MagicMock(returncode=0),
                MagicMock(returncode=1),
                MagicMock(returncode=0),
                MagicMock(returncode=0),
            ],
        ) as mock_run:
            publish_mod.git_push()
        assert mock_run.call_count == 4
        assert all(call.kwargs.get("timeout") == 30 for call in mock_run.call_args_list)

        # Error de git no rompe
        with patch.object(
            publish_mod.subprocess,
            "run",
            side_effect=subprocess.CalledProcessError(1, "git", stderr="boom"),
        ):
            publish_mod.git_push()

