"""Tests para main.py — parallel scraping, source pooling, ciclo, blindspot."""

import json
from unittest.mock import MagicMock, patch

import pytest


@pytest.fixture(autouse=True)
def _isolate_main_runtime_files(tmp_path, monkeypatch):
    """Evita que pytest sobrescriba archivos reales en runtime/."""
    import informativo_raw.main as main
    monkeypatch.setattr(main, "RUNTIME_DIR", str(tmp_path))
    monkeypatch.setattr(main, "_POOLING_COUNTER_PATH", str(tmp_path / ".scrape_counter.json"))
    monkeypatch.setattr(main, "_SOURCE_HEALTH_PATH", str(tmp_path / "source_health.json"))


class TestDebeScrapear:
    """Tests para _debe_scrapear() que implementa source pooling."""

    def _set_contador(self, valor: int):
        """Escribe el contador persistente (reemplaza main._cycle_counter)."""
        import informativo_raw.main as main
        main._escribir_contador(valor)

    def test_cables_siempre(self):
        """Frecuencia 1 → siempre se scrapea."""
        from informativo_raw.main import _debe_scrapear
        for ciclo in range(10):
            self._set_contador(ciclo)
            assert _debe_scrapear("AP") is True
            assert _debe_scrapear("EFE") is True

    def test_comunitarias_cada_dos(self):
        """Frecuencia 2 → pares."""
        from informativo_raw.main import _debe_scrapear
        for ciclo in range(10):
            self._set_contador(ciclo)
            esperado = (ciclo % 2 == 0)
            assert _debe_scrapear("ANRED") == esperado, f"ciclo {ciclo}: esperado {esperado}"

    def test_zonawest_cada_tres(self):
        """Frecuencia 3 → múltiplos de 3."""
        from informativo_raw.main import _debe_scrapear
        for ciclo in range(12):
            self._set_contador(ciclo)
            esperado = (ciclo % 3 == 0)
            assert _debe_scrapear("UNMEDIO") == esperado, f"ciclo {ciclo}: esperado {esperado}"

    def test_secundarias_cada_cuatro(self):
        """Frecuencia 4 → múltiplos de 4."""
        from informativo_raw.main import _debe_scrapear
        for ciclo in range(12):
            self._set_contador(ciclo)
            esperado = (ciclo % 4 == 0)
            assert _debe_scrapear("RT") == esperado, f"ciclo {ciclo}: esperado {esperado}"

    def test_desconocidas_default(self):
        """Fuente desconocida usa TIER_SCRAPE_FREQUENCY['default']."""
        from informativo_raw.config import TIER_SCRAPE_FREQUENCY
        from informativo_raw.main import _debe_scrapear

        freq = TIER_SCRAPE_FREQUENCY["default"]
        for ciclo in range(freq * 3):
            self._set_contador(ciclo)
            assert _debe_scrapear("UNKNOWN") == (ciclo % freq == 0)


class TestProcesarFuente:
    """Tests para _procesar_fuente en worker thread."""

    @patch("informativo_raw.main.get_source_instance")
    def test_exitosa(self, mock_get_source):
        """Fuente exitosa guarda artículos."""
        from informativo_raw.main import _procesar_fuente
        from informativo_raw.config import SOURCES

        mock_scraper = MagicMock()
        mock_scraper.scrape_with_backoff.return_value = [
            {"source": "TEST", "title": "A1", "url": "https://test.com/1", "preview": ""},
            {"source": "TEST", "title": "A2", "url": "https://test.com/2", "preview": ""},
        ]
        mock_get_source.return_value = mock_scraper

        mock_store = MagicMock()
        mock_store.save_many.return_value = (2, 0)

        resultado = _procesar_fuente("TEST", SOURCES["NA"], mock_store)
        assert resultado["saved"] == 2
        assert resultado["skipped"] == 0
        assert resultado["error"] is None
        assert len(resultado["articles"]) == 2
        mock_store.save_many.assert_called_once()

    @patch("informativo_raw.main.get_source_instance")
    def test_sin_articulos(self, mock_get_source):
        """Fuente que no devuelve artículos no guarda nada."""
        from informativo_raw.main import _procesar_fuente
        from informativo_raw.config import SOURCES

        mock_scraper = MagicMock()
        mock_scraper.scrape_with_backoff.return_value = []
        mock_get_source.return_value = mock_scraper

        mock_store = MagicMock()

        resultado = _procesar_fuente("TEST", SOURCES["NA"], mock_store)
        assert resultado["saved"] == 0
        assert resultado["error"] is None
        mock_store.save_many.assert_not_called()

    @patch("informativo_raw.main.get_source_instance")
    def test_error_en_scraper(self, mock_get_source):
        """Error en scrape capturado y reportado."""
        from informativo_raw.main import _procesar_fuente
        from informativo_raw.config import SOURCES

        mock_scraper = MagicMock()
        mock_scraper.scrape_with_backoff.side_effect = RuntimeError("Timeout")
        mock_get_source.return_value = mock_scraper

        mock_store = MagicMock()

        resultado = _procesar_fuente("TEST", SOURCES["NA"], mock_store)
        assert resultado["saved"] == 0
        assert resultado["error"] is not None
        assert "Timeout" in resultado["error"]

    @patch("informativo_raw.main.get_source_instance")
    def test_clasificacion_habilitada(self, mock_get_source):
        """Con ENABLE_CLASSIFIER=True, cada artículo se clasifica."""
        from informativo_raw.main import _procesar_fuente
        from informativo_raw.config import SOURCES

        mock_scraper = MagicMock()
        mock_scraper.scrape_with_backoff.return_value = [
            {"source": "TEST", "title": "A", "url": "https://test.com/a", "preview": ""},
        ]
        mock_get_source.return_value = mock_scraper

        mock_store = MagicMock()
        mock_store.save_many.return_value = (1, 0)

        with patch("informativo_raw.main.ENABLE_CLASSIFIER", True), \
             patch("informativo_raw.main.classify_article") as mock_cls:
            mock_cls.return_value = '{"topic": "POL", "geo": "AR"}'
            resultado = _procesar_fuente("TEST", SOURCES["NA"], mock_store)
            assert resultado["saved"] == 1
            mock_cls.assert_called_once()

    @patch("informativo_raw.main.get_source_instance")
    def test_chequeado_guarda_factchecks(self, mock_get_source):
        """CHEQUEADO extrae fact-checks de artículos."""
        from informativo_raw.main import _procesar_fuente
        from informativo_raw.config import SOURCES

        mock_scraper = MagicMock()
        mock_scraper.scrape_with_backoff.return_value = [
            {"source": "CHEQUEADO", "title": "Check A", "url": "https://c.com/a",
             "preview": "", "_factcheck_claim": "Claim A", "_factcheck_verdict": "Falso"},
        ]
        mock_get_source.return_value = mock_scraper

        mock_store = MagicMock()
        mock_store.save_many.return_value = (1, 0)
        mock_store.save_factcheck.return_value = True

        with patch("informativo_raw.main.ENABLE_CLASSIFIER", False):
            resultado = _procesar_fuente("CHEQUEADO", SOURCES["NA"], mock_store)
        assert resultado["saved"] == 1
        assert resultado["fc_saved"] == 1
        mock_store.save_factcheck.assert_called_once()

    @patch("informativo_raw.main.get_source_instance")
    def test_chequeado_sin_factcheck(self, mock_get_source):
        """CHEQUEADO sin claim/verdict no guarda fact-check."""
        from informativo_raw.main import _procesar_fuente
        from informativo_raw.config import SOURCES

        mock_scraper = MagicMock()
        mock_scraper.scrape_with_backoff.return_value = [
            {"source": "CHEQUEADO", "title": "Normal", "url": "https://c.com/n",
             "preview": ""},
        ]
        mock_get_source.return_value = mock_scraper

        mock_store = MagicMock()
        mock_store.save_many.return_value = (1, 0)

        with patch("informativo_raw.main.ENABLE_CLASSIFIER", False):
            resultado = _procesar_fuente("CHEQUEADO", SOURCES["NA"], mock_store)
        assert resultado["saved"] == 1
        assert resultado["fc_saved"] == 0
        mock_store.save_factcheck.assert_not_called()

    @patch("informativo_raw.main.get_source_instance")
    def test_clasificador_desactivado(self, mock_get_source):
        """Con ENABLE_CLASSIFIER=False, no se clasifica."""
        from informativo_raw.main import _procesar_fuente
        from informativo_raw.config import SOURCES

        mock_scraper = MagicMock()
        mock_scraper.scrape_with_backoff.return_value = [
            {"source": "TEST", "title": "A", "url": "https://test.com/a", "preview": ""},
        ]
        mock_get_source.return_value = mock_scraper

        mock_store = MagicMock()
        mock_store.save_many.return_value = (1, 0)

        with patch("informativo_raw.main.ENABLE_CLASSIFIER", False), \
             patch("informativo_raw.main.classify_article") as mock_cls:
            resultado = _procesar_fuente("TEST", SOURCES["NA"], mock_store)
            assert resultado["saved"] == 1
            mock_cls.assert_not_called()

    @patch("informativo_raw.main.get_source_instance")
    def test_error_en_save_many(self, mock_get_source):
        """Error en store.save_many se captura."""
        from informativo_raw.main import _procesar_fuente
        from informativo_raw.config import SOURCES

        mock_scraper = MagicMock()
        mock_scraper.scrape_with_backoff.return_value = [
            {"source": "TEST", "title": "A", "url": "https://test.com/a", "preview": ""},
        ]
        mock_get_source.return_value = mock_scraper

        mock_store = MagicMock()
        mock_store.save_many.side_effect = ValueError("DB constraint")

        with patch("informativo_raw.main.ENABLE_CLASSIFIER", False):
            resultado = _procesar_fuente("TEST", SOURCES["NA"], mock_store)
        assert resultado["error"] is not None
        assert "DB constraint" in resultado["error"]


class TestGetSourceInstance:
    """Tests para get_source_instance()."""

    @patch("informativo_raw.main.get_source_class")
    def test_retorna_instancia(self, mock_get_class):
        """get_source_instance crea y retorna un scraper."""
        from informativo_raw.main import get_source_instance

        mock_cls = MagicMock()
        mock_cls.return_value = "SCRAPER_INSTANCE"
        mock_get_class.return_value = mock_cls

        instance = get_source_instance("AP", {"name": "Test"})
        assert instance == "SCRAPER_INSTANCE"
        mock_cls.assert_called_once_with("AP", {"name": "Test"})


class TestSourceHealth:
    """Tests para el reporte persistente de salud por fuente."""

    def test_escribe_resultados_y_omitidas(self, tmp_path):
        import json
        import informativo_raw.main as main

        health_path = tmp_path / "source_health.json"
        with patch.object(main, "_SOURCE_HEALTH_PATH", str(health_path)), \
             patch.object(main, "RUNTIME_DIR", str(tmp_path)):
            main._escribir_salud_fuentes(
                7,
                {
                    "AP": {
                        "saved": 3,
                        "skipped": 1,
                        "fc_saved": 0,
                        "error": None,
                        "articles": [{"title": "A"}],
                    },
                    "EFE": {
                        "saved": 0,
                        "skipped": 0,
                        "fc_saved": 0,
                        "error": "403 Forbidden",
                    },
                },
                [("RT", "pooling (ciclo 7 % 4 != 0)")],
            )

        payload = json.loads(health_path.read_text())
        assert payload["cycle"] == 7
        assert payload["sources"]["AP"]["status"] == "ok"
        assert payload["sources"]["AP"]["saved"] == 3
        assert payload["sources"]["EFE"]["status"] == "error"
        assert payload["sources"]["RT"] == {
            "status": "omitted",
            "reason": "pooling (ciclo 7 % 4 != 0)",
        }


class TestRun:
    """Tests para run() — integración parcial."""

    @patch("informativo_raw.main.get_source_class")
    @patch("informativo_raw.main.SqliteStore")
    @patch("informativo_raw.main.ThreadPoolExecutor")
    def test_run_ciclo_incrementa(self, mock_executor, mock_store, mock_get_class):
        """run() incrementa el contador de ciclo."""
        import informativo_raw.main as main
        main._escribir_contador(0)
        counter_before = main._leer_contador()

        mock_ctx = MagicMock()
        mock_executor.return_value.__enter__.return_value = mock_ctx
        fut = MagicMock()
        mock_ctx.submit.return_value = fut

        mock_instance = MagicMock()
        mock_instance.count.return_value = 42
        mock_store.return_value = mock_instance

        mock_cls = MagicMock()
        mock_get_class.return_value = mock_cls

        # Usar SOURCES con solo "AP" (cable, freq=1 → siempre scrapea)
        test_sources = {
            "AP": {"name": "Test", "url": "https://a.com", "status": "active", "type": "cable"},
        }

        as_completed_mock = MagicMock(return_value=[])

        with patch("informativo_raw.main.SOURCES", test_sources), \
             patch("informativo_raw.main.as_completed", as_completed_mock):
            main.run()

        assert main._leer_contador() == counter_before + 1

    @patch("informativo_raw.main.get_source_class")
    @patch("informativo_raw.main.SqliteStore")
    @patch("informativo_raw.main.ThreadPoolExecutor")
    def test_run_filtra_fuentes_inactivas(self, mock_executor, mock_store, mock_get_class):
        """Fuentes con status != 'active' se omiten."""
        import informativo_raw.main as main
        from informativo_raw.main import run

        main._escribir_contador(0)

        # Usar keys que SÍ existen en tier lists de get_scrape_frequency()
        # "AP" está en TIER_CABLES (freq=1 → siempre se scrapea)
        # "RT" está en TIER_SECUNDARIAS (freq=4 → en ciclo 0: %4==0)
        test_sources = {
            "AP": {"name": "Active", "url": "https://a.com", "status": "active", "type": "cable"},
            "RT": {"name": "Secundaria", "url": "https://b.com", "status": "paused", "type": "secondary"},
        }

        # Configurar contexto del executor
        mock_ctx = MagicMock()
        mock_executor.return_value.__enter__.return_value = mock_ctx
        fut = MagicMock()
        mock_ctx.submit.return_value = fut

        # Configurar store mock
        mock_instance = MagicMock()
        mock_instance.count.return_value = 0
        mock_store.return_value = mock_instance

        mock_cls = MagicMock()
        mock_get_class.return_value = mock_cls

        with patch("informativo_raw.main.SOURCES", test_sources), \
             patch("informativo_raw.main.as_completed", return_value=[]):
            run()

        submitted_keys = [
            call.args[1] for call in mock_ctx.submit.call_args_list
        ]
        assert "AP" in submitted_keys, f"Submit llamado con: {submitted_keys}"
        assert "RT" not in submitted_keys, f"RT (inactiva) no debería estar: {submitted_keys}"

    @patch("informativo_raw.main.get_source_class")
    @patch("informativo_raw.main.SqliteStore")
    @patch("informativo_raw.main.ThreadPoolExecutor")
    def test_run_blindspot_detection(self, mock_executor, mock_store, mock_get_class):
        """run() ejecuta blindspot detection con artículos."""
        import informativo_raw.main as main
        from informativo_raw.main import run

        main._escribir_contador(0)
        test_sources = {
            "AP": {"name": "Active", "url": "https://a.com", "status": "active", "type": "cable"},
        }

        # Simular worker que devuelve artículos
        mock_fut = MagicMock()
        mock_fut.result.return_value = {
            "source": "AP", "saved": 2, "skipped": 0, "error": None,
            "fc_saved": 0, "articles": [{"title": "Noticia 1"}, {"title": "Noticia 2"}],
        }

        mock_ctx = MagicMock()
        mock_executor.return_value.__enter__.return_value = mock_ctx
        # submit(fn, *args) → retorna el futuro
        mock_ctx.submit.return_value = mock_fut

        mock_instance = MagicMock()
        mock_instance.count.side_effect = [0, 2]  # antes y después
        mock_store.return_value = mock_instance

        with patch("informativo_raw.main.SOURCES", test_sources), \
             patch("informativo_raw.main.as_completed", return_value=[mock_fut]), \
             patch("informativo_raw.main.detectar_blindspots") as mock_bs:
            mock_bs.return_value = [{"fuente_alternativa": "ANRED", "titulo": "Tema ignorado"}]
            run()
            mock_bs.assert_called_once()

    @patch("informativo_raw.main.get_source_class")
    @patch("informativo_raw.main.SqliteStore")
    @patch("informativo_raw.main.ThreadPoolExecutor")
    def test_run_worker_error(self, mock_executor, mock_store, mock_get_class, tmp_path):
        """Error en worker future se captura en run() y se registra en source_health.json."""
        import informativo_raw.main as main
        from informativo_raw.main import run

        main._escribir_contador(0)
        test_sources = {
            "AP": {"name": "Active", "url": "https://a.com", "status": "active", "type": "cable"},
        }

        mock_fut = MagicMock()
        mock_fut.result.side_effect = RuntimeError("Worker crashed")

        mock_ctx = MagicMock()
        mock_executor.return_value.__enter__.return_value = mock_ctx
        mock_ctx.submit.return_value = mock_fut

        mock_instance = MagicMock()
        mock_instance.count.return_value = 0
        mock_store.return_value = mock_instance

        with patch("informativo_raw.main.SOURCES", test_sources), \
             patch("informativo_raw.main.as_completed", return_value=[mock_fut]):
            run()

        payload = json.loads((tmp_path / "source_health.json").read_text(encoding="utf-8"))
        assert payload["sources"]["AP"]["status"] == "error"
        assert "Worker crashed" in payload["sources"]["AP"]["error"]
        assert payload["sources"]["AP"]["saved"] == 0

    @patch("informativo_raw.main.get_source_class")
    @patch("informativo_raw.main.SqliteStore")
    @patch("informativo_raw.main.ThreadPoolExecutor")
    def test_run_pooling_skips_out_of_cycle(self, mock_executor, mock_store, mock_get_class):
        """Fuentes con frecuencia > 1 se omiten si el ciclo no corresponde."""
        import informativo_raw.main as main
        from informativo_raw.main import run

        main._escribir_contador(1)  # ciclo impar → frecuencias pares NO scrapean

        # "UNMEDIO" está en TIER_ZONAWEST (freq=3)
        # "RT" está en TIER_SECUNDARIAS (freq=4)
        test_sources = {
            "AP": {"name": "Cable", "url": "https://a.com", "status": "active", "type": "cable"},
            "UNMEDIO": {"name": "ZW", "url": "https://z.com", "status": "active", "type": "community"},
            "RT": {"name": "Sec", "url": "https://r.com", "status": "active", "type": "secondary"},
        }

        mock_ctx = MagicMock()
        mock_executor.return_value.__enter__.return_value = mock_ctx
        mock_fut = MagicMock()
        mock_fut.result.return_value = {"source": "AP", "saved": 0, "skipped": 0,
                                         "error": None, "fc_saved": 0, "articles": []}
        mock_ctx.submit.return_value = mock_fut

        mock_instance = MagicMock()
        mock_instance.count.return_value = 0
        mock_store.return_value = mock_instance

        with patch("informativo_raw.main.SOURCES", test_sources), \
             patch("informativo_raw.main.as_completed", return_value=[mock_fut]):
            run()

        # Solo AP (freq=1) se scrapea en ciclo 1
        submitted_keys = [
            call.args[1] for call in mock_ctx.submit.call_args_list
        ]
        assert submitted_keys == ["AP"], f"Solo AP debería scrapearse: {submitted_keys}"
