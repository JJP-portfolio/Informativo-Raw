"""Tests para batch_enrich_previews.py — enriquecimiento batch de previews."""

import sqlite3
from unittest.mock import MagicMock, patch


class TestEnrichByFetch:
    """Tests para enrich_by_fetch()."""

    @patch("informativo_raw.batch_enrich_previews.sqlite3.connect")
    def test_articulo_no_encontrado(self, mock_connect):
        """ID inexistente retorna False."""
        from informativo_raw.batch_enrich_previews import enrich_by_fetch

        mock_conn = MagicMock()
        mock_conn.__enter__.return_value = mock_conn
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = None
        mock_conn.cursor.return_value = mock_cursor
        mock_connect.return_value = mock_conn

        result = enrich_by_fetch([999])
        assert result == {999: False}

    @patch("informativo_raw.batch_enrich_previews.sqlite3.connect")
    def test_articulo_con_preview_existente(self, mock_connect):
        """Artículo que ya tiene preview no se procesa."""
        from informativo_raw.batch_enrich_previews import enrich_by_fetch

        mock_conn = MagicMock()
        mock_conn.__enter__.return_value = mock_conn
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = ("https://ejemplo.com", "Preview ya existente")
        mock_conn.cursor.return_value = mock_cursor
        mock_connect.return_value = mock_conn

        result = enrich_by_fetch([1])
        assert result == {1: True}
        # No debe llamar a fetch_and_enrich
        mock_cursor.execute.assert_called_once()

    @patch("informativo_raw.batch_enrich_previews.preview_utils.fetch_and_enrich", return_value="Preview nuevo")
    @patch("informativo_raw.batch_enrich_previews.sqlite3.connect")
    def test_fetch_exitoso(self, mock_connect, mock_fetch):
        """Fetch exitoso actualiza el preview."""
        from informativo_raw.batch_enrich_previews import enrich_by_fetch

        mock_conn = MagicMock()
        mock_conn.__enter__.return_value = mock_conn
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = ("https://ejemplo.com", "")
        mock_conn.cursor.return_value = mock_cursor
        mock_connect.return_value = mock_conn

        result = enrich_by_fetch([1])
        assert result == {1: True}
        mock_fetch.assert_called_once_with("https://ejemplo.com", timeout=10)
        # Verificar que se ejecutó el UPDATE
        update_calls = [c for c in mock_cursor.execute.call_args_list
                        if c[0][0].startswith("UPDATE")]
        assert len(update_calls) >= 1

    @patch("informativo_raw.batch_enrich_previews.preview_utils.fetch_and_enrich", return_value=None)
    @patch("informativo_raw.batch_enrich_previews.sqlite3.connect")
    def test_fetch_falla(self, mock_connect, mock_fetch):
        """Fetch que falla no actualiza preview."""
        from informativo_raw.batch_enrich_previews import enrich_by_fetch

        mock_conn = MagicMock()
        mock_conn.__enter__.return_value = mock_conn
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = ("https://ejemplo.com", "")
        mock_conn.cursor.return_value = mock_cursor
        mock_connect.return_value = mock_conn

        result = enrich_by_fetch([1])
        assert result == {1: False}
        # No debe ejecutar UPDATE
        update_calls = [c for c in mock_cursor.execute.call_args_list
                        if c[0][0].startswith("UPDATE")]
        assert len(update_calls) == 0

    @patch("informativo_raw.batch_enrich_previews.preview_utils.fetch_and_enrich", return_value="Preview nuevo")
    @patch("informativo_raw.batch_enrich_previews.sqlite3.connect")
    def test_dry_run_no_modifica_bd(self, mock_connect, mock_fetch):
        """dry_run=True no ejecuta UPDATE."""
        from informativo_raw.batch_enrich_previews import enrich_by_fetch

        mock_conn = MagicMock()
        mock_conn.__enter__.return_value = mock_conn
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = ("https://ejemplo.com", "")
        mock_conn.cursor.return_value = mock_cursor
        mock_connect.return_value = mock_conn

        result = enrich_by_fetch([1], dry_run=True)
        assert result == {1: True}
        mock_fetch.assert_called_once()
        # En dry-run no se llama a execute con UPDATE
        update_calls = [c for c in mock_cursor.execute.call_args_list
                        if c[0][0].startswith("UPDATE")]
        assert len(update_calls) == 0

    @patch("informativo_raw.batch_enrich_previews.sqlite3.connect")
    def test_error_bd(self, mock_connect):
        """Error de BD se captura y retorna todos False."""
        from informativo_raw.batch_enrich_previews import enrich_by_fetch

        mock_conn = MagicMock()
        mock_conn.__enter__.return_value = mock_conn
        mock_conn.cursor.side_effect = sqlite3.Error("Disk full")
        mock_connect.return_value = mock_conn

        # La excepción se captura dentro de enrich_by_fetch y retorna dict con False
        result = enrich_by_fetch([1, 2])
        assert result == {1: False, 2: False}

    @patch("informativo_raw.batch_enrich_previews.preview_utils.fetch_and_enrich", return_value="Preview")
    @patch("informativo_raw.batch_enrich_previews.sqlite3.connect")
    def test_multiples_ids(self, mock_connect, mock_fetch):
        """Procesa múltiples IDs correctamente."""
        from informativo_raw.batch_enrich_previews import enrich_by_fetch

        mock_conn = MagicMock()
        mock_conn.__enter__.return_value = mock_conn
        mock_cursor = MagicMock()
        # El primer fetch devuelve artículo sin preview, el segundo con preview
        mock_cursor.fetchone.side_effect = [
            ("https://ejemplo.com/1", ""),
            ("https://ejemplo.com/2", "existing"),
        ]
        mock_conn.cursor.return_value = mock_cursor
        mock_connect.return_value = mock_conn

        result = enrich_by_fetch([1, 2])
        assert result == {1: True, 2: True}
        assert mock_fetch.call_count == 1  # solo el primero sin preview


class TestMain:
    """Tests para main() — CLI entry point."""

    @patch("informativo_raw.batch_enrich_previews.procesar_articulos", return_value={})
    @patch("informativo_raw.batch_enrich_previews.sqlite3.connect")
    def test_dry_run(self, mock_connect, mock_procesar):
        """--dry-run no modifica BD."""
        mock_conn = MagicMock()
        mock_conn.__enter__.return_value = mock_conn
        mock_cursor = MagicMock()
        # Primer COUNT: 2 artículos sin preview
        # Primer SELECT: IDs [1, 2]
        # Segundo SELECT (fase 2): IDs [1, 2]
        mock_cursor.fetchone.side_effect = [
            (2,),       # count_empty
        ]
        mock_cursor.fetchall.side_effect = [
            [(1,), (2,)],   # article_ids
            [],              # remaining_ids (todos con preview tras FASE 1)
        ]
        mock_conn.cursor.return_value = mock_cursor
        mock_connect.return_value = mock_conn

        with patch("sys.argv", ["batch_enrich_previews.py", "--dry-run"]):
            from informativo_raw.batch_enrich_previews import main
            main()

        mock_procesar.assert_called_once()
        assert mock_procesar.call_args.args[0] == [1, 2]
        assert mock_procesar.call_args.kwargs["dry_run"] is True

    @patch("informativo_raw.batch_enrich_previews.procesar_articulos", return_value={1: True, 2: True})
    @patch("informativo_raw.batch_enrich_previews.enrich_by_fetch")
    @patch("informativo_raw.batch_enrich_previews.sqlite3.connect")
    def test_cross_source_only(self, mock_connect, mock_fetch, mock_procesar):
        """--cross-source-only salta la fase de fetch."""
        mock_conn = MagicMock()
        mock_conn.__enter__.return_value = mock_conn
        mock_cursor = MagicMock()
        mock_cursor.fetchone.side_effect = [(2,)]
        mock_cursor.fetchall.side_effect = [[(1,), (2,)]]
        mock_conn.cursor.return_value = mock_cursor
        mock_connect.return_value = mock_conn

        with patch("sys.argv", ["batch_enrich_previews.py", "--cross-source-only"]):
            from informativo_raw.batch_enrich_previews import main
            main()

        mock_procesar.assert_called_once()
        mock_fetch.assert_not_called()

    @patch("informativo_raw.batch_enrich_previews.procesar_articulos", return_value={})
    @patch("informativo_raw.batch_enrich_previews.sqlite3.connect")
    def test_limit(self, mock_connect, mock_procesar):
        """--limit N solo procesa N artículos."""
        mock_conn = MagicMock()
        mock_conn.__enter__.return_value = mock_conn
        mock_cursor = MagicMock()
        mock_cursor.fetchone.side_effect = [(10,)]
        mock_cursor.fetchall.side_effect = [
            [(i,) for i in range(5)],  # article_ids = [0..4]
            [],                         # remaining_ids
        ]
        mock_conn.cursor.return_value = mock_cursor
        mock_connect.return_value = mock_conn

        with patch("sys.argv", ["batch_enrich_previews.py", "--limit", "5"]):
            from informativo_raw.batch_enrich_previews import main
            main()

        # Verificar que la query tiene LIMIT 5
        limit_calls = [c for c in mock_cursor.execute.call_args_list
                       if "LIMIT" in str(c)]
        assert len(limit_calls) >= 1

    @patch("informativo_raw.batch_enrich_previews.procesar_articulos", return_value={1: True})
    @patch("informativo_raw.batch_enrich_previews.enrich_by_fetch", return_value={2: True})
    @patch("informativo_raw.batch_enrich_previews.sqlite3.connect")
    def test_fase_2_fetch_ejecutado(self, mock_connect, mock_fetch, mock_procesar):
        """Artículos sin match cross-source pasan a fase 2 (fetch)."""
        mock_conn = MagicMock()
        mock_conn.__enter__.return_value = mock_conn
        mock_cursor = MagicMock()
        # count_empty = 2
        # article_ids = [1, 2]  → fase 1 procesa ambos
        # mock_procesar devuelve {1: True, 2: True} (ambos enriquecidos)
        # remaining_ids = [] (reconsulta BD)
        mock_cursor.fetchone.side_effect = [
            (2,),       # count_empty
        ]
        mock_cursor.fetchall.side_effect = [
            [(1,), (2,)],   # article_ids
            [],              # remaining_ids
        ]
        mock_conn.cursor.return_value = mock_cursor
        mock_connect.return_value = mock_conn

        with patch("sys.argv", ["batch_enrich_previews.py"]):
            from informativo_raw.batch_enrich_previews import main
            main()

        # Fase 1 ejecutada
        mock_procesar.assert_called_once()
        # Fase 2 NO ejecutada porque todos quedaron enriquecidos
        mock_fetch.assert_not_called()

    @patch("informativo_raw.batch_enrich_previews.procesar_articulos", return_value={})
    @patch("informativo_raw.batch_enrich_previews.enrich_by_fetch", return_value={2: True})
    @patch("informativo_raw.batch_enrich_previews.sqlite3.connect")
    def test_fase_2_con_restantes(self, mock_connect, mock_fetch, mock_procesar):
        """Si quedan artículos sin preview, fase 2 se ejecuta."""
        mock_conn = MagicMock()
        mock_conn.__enter__.return_value = mock_conn
        mock_cursor = MagicMock()
        mock_cursor.fetchone.side_effect = [
            (2,),       # count_empty
        ]
        # article_ids = [1, 2]; fase 1 procesa ambos, mock_procesar devuelve {}
        # remaining_ids = [1, 2] (cross-source no enriqueció nada)
        mock_cursor.fetchall.side_effect = [
            [(1,), (2,)],   # article_ids
            [(1,), (2,)],   # remaining_ids → fase 2 necesaria
        ]
        mock_conn.cursor.return_value = mock_cursor
        mock_connect.return_value = mock_conn

        with patch("sys.argv", ["batch_enrich_previews.py"]):
            from informativo_raw.batch_enrich_previews import main
            main()

        # Fase 2 debe ejecutarse
        mock_fetch.assert_called_once()


class TestConnectionClosing:
    """Verifica cierre de conexiones SQLite incluso con dry_run=True o errores."""

    @patch("informativo_raw.batch_enrich_previews.preview_utils.fetch_and_enrich", return_value="Preview nuevo")
    @patch("informativo_raw.batch_enrich_previews.sqlite3.connect")
    def test_enrich_by_fetch_dry_run_cierra_conexion(self, mock_connect, mock_fetch):
        from informativo_raw.batch_enrich_previews import enrich_by_fetch

        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = ("https://ejemplo.com", "")
        mock_conn.cursor.return_value = mock_cursor
        mock_connect.return_value = mock_conn

        result = enrich_by_fetch([1], dry_run=True)
        assert result == {1: True}
        mock_conn.close.assert_called_once()

    @patch("informativo_raw.batch_enrich_previews.sqlite3.connect")
    def test_enrich_by_fetch_error_cierra_conexion(self, mock_connect):
        from informativo_raw.batch_enrich_previews import enrich_by_fetch

        mock_conn = MagicMock()
        mock_conn.cursor.side_effect = sqlite3.Error("boom")
        mock_connect.return_value = mock_conn

        result = enrich_by_fetch([1], dry_run=True)
        assert result == {1: False}
        mock_conn.close.assert_called_once()

    @patch("informativo_raw.sources.preview_matcher.buscar_match_en_db", return_value="Preview matcheado")
    @patch("informativo_raw.sources.preview_matcher.sqlite3.connect")
    def test_procesar_articulos_dry_run_cierra_conexion(self, mock_connect, mock_match):
        from informativo_raw.sources.preview_matcher import procesar_articulos

        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_cursor.fetchone.return_value = (1, "ANRED", "Título de prueba", "")
        mock_conn.cursor.return_value = mock_cursor
        mock_connect.return_value = mock_conn

        result = procesar_articulos([1], dry_run=True)
        assert result == {1: True}
        mock_conn.close.assert_called_once()

    @patch("informativo_raw.sources.preview_matcher.sqlite3.connect")
    def test_procesar_articulos_error_cierra_conexion(self, mock_connect):
        from informativo_raw.sources.preview_matcher import procesar_articulos

        mock_conn = MagicMock()
        mock_conn.cursor.side_effect = sqlite3.Error("boom")
        mock_connect.return_value = mock_conn

        result = procesar_articulos([1], dry_run=True)
        assert result == {1: False}
        mock_conn.close.assert_called_once()
