"""Tests para preview_enricher.py — enriquecedor de previews vía BD + live fetch."""

import json
import sqlite3
from contextlib import closing
import sys
from unittest.mock import patch

import pytest

from informativo_raw.preview_enricher import enrich_articles, main


def _seed(temp_store, make_article, *, url: str, preview: str) -> int:
    """Inserta un artículo real en temp_store y devuelve su id."""
    assert temp_store.save_article(make_article(url=url, preview=preview)) is True
    with closing(sqlite3.connect(temp_store.db_path)) as conn, conn:
        return conn.execute("SELECT id FROM articles WHERE url = ?", (url,)).fetchone()[0]


# ══════════════════════════════════════════════════════════
#  enrich_articles
# ══════════════════════════════════════════════════════════


class TestEnrichArticles:
    def test_articulo_no_encontrado(self, temp_store, monkeypatch):
        """Artículo inexistente en BD devuelve string vacío."""
        monkeypatch.setattr("informativo_raw.preview_enricher.DB_PATH", temp_store.db_path)

        result = enrich_articles([999])

        assert result == {999: ""}

    def test_articulo_con_preview_existente(self, temp_store, make_article, monkeypatch):
        """Artículo con preview no vacío no hace fetch."""
        monkeypatch.setattr("informativo_raw.preview_enricher.DB_PATH", temp_store.db_path)
        preview = "Preview existente con contenido importante"
        aid = _seed(temp_store, make_article, url="https://ejemplo.com/noticia", preview=preview)

        with patch("informativo_raw.preview_enricher.preview_utils.fetch_and_enrich") as mock_fetch:
            result = enrich_articles([aid])

        assert result == {aid: preview}
        mock_fetch.assert_not_called()

    def test_articulo_necesita_enrich(self, temp_store, make_article, monkeypatch):
        """Artículo sin preview hace fetch_and_enrich y persiste el UPDATE en SQLite."""
        monkeypatch.setattr("informativo_raw.preview_enricher.DB_PATH", temp_store.db_path)
        aid = _seed(temp_store, make_article, url="https://ejemplo.com/noticia", preview="")
        nuevo = "Preview enriquecido con contenido fresco de la URL"

        with patch(
            "informativo_raw.preview_enricher.preview_utils.fetch_and_enrich",
            return_value=nuevo,
        ) as mock_fetch:
            result = enrich_articles([aid])

        assert result == {aid: nuevo}
        mock_fetch.assert_called_once_with("https://ejemplo.com/noticia", 10)
        stored = temp_store.get_articles_by_ids([aid], fields="full")
        assert len(stored) == 1
        assert stored[0]["preview"] == nuevo

    def test_articulo_preview_con_solo_espacios(self, temp_store, make_article, monkeypatch):
        """Preview con solo whitespace cuenta como vacío y se actualiza en BD."""
        monkeypatch.setattr("informativo_raw.preview_enricher.DB_PATH", temp_store.db_path)
        aid = _seed(temp_store, make_article, url="https://ejemplo.com/noticia", preview="   \n  ")
        nuevo = "Preview nuevo desde la URL"

        with patch(
            "informativo_raw.preview_enricher.preview_utils.fetch_and_enrich",
            return_value=nuevo,
        ) as mock_fetch:
            result = enrich_articles([aid])

        assert result == {aid: nuevo}
        mock_fetch.assert_called_once_with("https://ejemplo.com/noticia", 10)
        assert temp_store.get_articles_by_ids([aid], fields="full")[0]["preview"] == nuevo

    def test_multiples_articulos(self, temp_store, make_article, monkeypatch):
        """Varios artículos: solo los vacíos disparan fetch y UPDATE."""
        monkeypatch.setattr("informativo_raw.preview_enricher.DB_PATH", temp_store.db_path)
        id_a = _seed(temp_store, make_article, url="https://a.com/1", preview="Preview existente de A")
        id_b = _seed(temp_store, make_article, url="https://b.com/2", preview="")
        id_c = _seed(temp_store, make_article, url="https://c.com/3", preview="Preview existente de C")

        def fetch_side(url, timeout):
            return "Preview enriquecido de B" if "b.com" in url else ""

        with patch(
            "informativo_raw.preview_enricher.preview_utils.fetch_and_enrich",
            side_effect=fetch_side,
        ) as mock_fetch:
            result = enrich_articles([id_a, id_b, id_c])

        assert result == {
            id_a: "Preview existente de A",
            id_b: "Preview enriquecido de B",
            id_c: "Preview existente de C",
        }
        assert mock_fetch.call_count == 1
        assert temp_store.get_articles_by_ids([id_b], fields="full")[0]["preview"] == "Preview enriquecido de B"

    def test_error_bd(self):
        """Error de BD devuelve strings vacíos para todos."""
        with patch("informativo_raw.preview_enricher.sqlite3.connect", side_effect=sqlite3.Error("Disk full")):
            result = enrich_articles([1, 2, 3])

        assert result == {1: "", 2: "", 3: ""}

    def test_timeout_pasado(self, temp_store, make_article, monkeypatch):
        """Timeout personalizado se pasa a fetch_and_enrich."""
        monkeypatch.setattr("informativo_raw.preview_enricher.DB_PATH", temp_store.db_path)
        aid = _seed(temp_store, make_article, url="https://ejemplo.com/noticia", preview="")

        with patch(
            "informativo_raw.preview_enricher.preview_utils.fetch_and_enrich",
            return_value="Preview con timeout custom",
        ) as mock_fetch:
            enrich_articles([aid], timeout=30)

        mock_fetch.assert_called_once_with("https://ejemplo.com/noticia", 30)


# ══════════════════════════════════════════════════════════
#  main (CLI)
# ══════════════════════════════════════════════════════════


class TestMainCLI:
    @patch("informativo_raw.preview_enricher.enrich_articles", return_value={1: "preview de prueba con contenido importante"})
    def test_json_output(self, mock_enrich, capsys):
        """Salida JSON por default."""
        with patch.object(sys, "argv", ["preview_enricher.py", "--ids", "1"]):
            main()

        parsed = json.loads(capsys.readouterr().out)
        assert parsed == {"1": "preview de prueba con contenido importante"}

    @patch("informativo_raw.preview_enricher.enrich_articles", return_value={1: 'preview con comillas "dobles" y texto'})
    def test_csv_output_escaping(self, mock_enrich, capsys):
        """Salida CSV escapa comillas dobles."""
        with patch.object(sys, "argv", ["preview_enricher.py", "--ids", "1", "--output", "csv"]):
            main()

        assert capsys.readouterr().out.strip() == '1,"preview con comillas ""dobles"" y texto"'

    @patch("informativo_raw.preview_enricher.enrich_articles", return_value={})
    def test_csv_output_vacio(self, mock_enrich, capsys):
        """CSV con resultado vacío."""
        with patch.object(sys, "argv", ["preview_enricher.py", "--ids", "999", "--output", "csv"]):
            main()

        assert capsys.readouterr().out == ""

    @patch("informativo_raw.preview_enricher.enrich_articles", return_value={1: "preview uno", 2: "preview dos"})
    def test_csv_multiple(self, mock_enrich, capsys):
        """CSV con múltiples artículos."""
        with patch.object(sys, "argv", ["preview_enricher.py", "--ids", "1,2", "--output", "csv"]):
            main()

        outputs = capsys.readouterr().out.splitlines()
        assert outputs == ['1,"preview uno"', '2,"preview dos"']

    def test_ids_invalidos(self, capsys):
        """IDs no numéricos producen error en stderr y exit code 1."""
        with (
            patch.object(sys, "argv", ["preview_enricher.py", "--ids", "abc,def"]),
            pytest.raises(SystemExit) as excinfo,
        ):
            main()

        assert excinfo.value.code == 1
        assert "error" in capsys.readouterr().err.lower()

    @patch("informativo_raw.preview_enricher.enrich_articles", return_value={1: "preview con contenido relevante"})
    def test_timeout_personalizado(self, mock_enrich, capsys):
        """--timeout se pasa a enrich_articles."""
        with patch.object(sys, "argv", ["preview_enricher.py", "--ids", "1", "--timeout", "30"]):
            main()

        mock_enrich.assert_called_once_with([1], timeout=30)

    @patch("informativo_raw.preview_enricher.enrich_articles", return_value={1: "preview A", 2: "preview B"})
    def test_json_multiples_ids(self, mock_enrich, capsys):
        """Varios IDs en JSON."""
        with patch.object(sys, "argv", ["preview_enricher.py", "--ids", "1,2"]):
            main()

        parsed = json.loads(capsys.readouterr().out)
        assert parsed == {"1": "preview A", "2": "preview B"}
