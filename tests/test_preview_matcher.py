"""Tests unitarios e integración SQLite real para sources/preview_matcher.py."""

import logging
import sqlite3
from contextlib import closing
import sys
import types
from datetime import datetime, timedelta

from informativo_raw.sources import preview_matcher


def _make_fixed_datetime(fixed_now: datetime):
    class _FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            if tz is not None:
                return fixed_now.astimezone(tz)
            return fixed_now

    return _FixedDatetime


def _insert_article(store, source, title, url, preview, scraped_at):
    with closing(sqlite3.connect(store.db_path)) as conn, conn:
        cursor = conn.execute(
            """
            INSERT INTO articles (source, title, url, preview, scraped_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (source, title, url, preview, scraped_at),
        )
        conn.commit()
        return cursor.lastrowid


def _get_preview(store, article_id):
    with closing(sqlite3.connect(store.db_path)) as conn, conn:
        row = conn.execute(
            "SELECT preview FROM articles WHERE id = ?",
            (article_id,),
        ).fetchone()
    return row[0]


# ── extraer_keywords ─────────────────────────────────────────────────────────


class TestExtraerKeywords:
    def test_removes_stopwords_punctuation_and_short_words(self):
        title = "El Gobierno anunció en 2026, un plan de energía para Argentina y the world!"
        assert preview_matcher.extraer_keywords(title) == [
            "gobierno",
            "anunció",
            "2026",
            "plan",
            "energía",
            "argentina",
            "world",
        ]

    def test_preserves_duplicates_as_implemented(self):
        # La deduplicación ocurre en buscar_match_en_db mediante set(...).
        assert preview_matcher.extraer_keywords("Crisis crisis energía") == [
            "crisis",
            "crisis",
            "energía",
        ]


# ── puntuar_match ────────────────────────────────────────────────────────────


class TestPuntuarMatch:
    def test_returns_zero_without_shared_keywords(self):
        score = preview_matcher.puntuar_match(
            {"inflación", "abril"},
            {"fútbol", "estadio"},
            "Inflación Abril",
            "Fútbol Estadio",
        )
        assert score == 0.0

    def test_high_score_with_shared_keywords_numbers_and_entities(self):
        title_a = "Argentina firmó acuerdo con Brasil por 2026 energía"
        title_b = "Argentina firmó acuerdo con Brasil por 2026 energía"
        kw = set(preview_matcher.extraer_keywords(title_a))
        score = preview_matcher.puntuar_match(kw, kw, title_a, title_b)
        assert score == 1.0

    def test_numbers_and_entities_boost_score_over_plain_ratio(self):
        base = preview_matcher.puntuar_match(
            {"acuerdo", "regional", "comercio", "exportaciones"},
            {"acuerdo", "regional", "aduana", "puertos"},
            "acuerdo regional comercio exportaciones",
            "acuerdo regional aduana puertos",
        )
        boosted = preview_matcher.puntuar_match(
            {"acuerdo", "regional", "2026", "mercosur"},
            {"acuerdo", "regional", "2026", "mercosur"},
            "Acuerdo Regional 2026 Mercosur",
            "Acuerdo Regional 2026 Mercosur",
        )
        assert boosted > base


# ── buscar_match_en_db ───────────────────────────────────────────────────────


class TestBuscarMatchEnDb:
    def test_returns_best_cross_source_match_and_excludes_invalid_candidates(
        self, temp_store, monkeypatch, fixed_now
    ):
        monkeypatch.setattr(preview_matcher, "datetime", _make_fixed_datetime(fixed_now))
        recent = (fixed_now - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S")
        old = (fixed_now - timedelta(days=45)).strftime("%Y-%m-%d %H:%M:%S")
        valid_best_preview = (
            "Los presidentes de Argentina y Brasil cerraron un acuerdo energético bilateral "
            "para ampliar la exportación de gas durante el próximo invierno."
        )
        other_preview = (
            "El acuerdo energético regional contempla inversiones en infraestructura ferroviaria "
            "y logística portuaria durante todo el próximo año fiscal."
        )

        target_id = _insert_article(
            temp_store,
            "ANRED",
            "Argentina y Brasil firman acuerdo energético 2026",
            "https://anred.test/target",
            "",
            recent,
        )
        # Misma fuente -> excluido
        _insert_article(
            temp_store,
            "ANRED",
            "Argentina y Brasil firman acuerdo energético 2026",
            "https://anred.test/same-source",
            valid_best_preview + " misma fuente",
            recent,
        )
        # Preview demasiado corto -> excluido
        _insert_article(
            temp_store,
            "EFE",
            "Argentina y Brasil firman acuerdo energético 2026",
            "https://efe.test/short-preview",
            "Demasiado corto",
            recent,
        )
        # Fuera de ventana -> excluido
        _insert_article(
            temp_store,
            "AP",
            "Argentina y Brasil firman acuerdo energético 2026",
            "https://ap.test/old",
            valid_best_preview + " viejo",
            old,
        )
        # Candidato válido pero con menor score
        _insert_article(
            temp_store,
            "NA",
            "Acuerdo energético regional en discusión",
            "https://na.test/partial",
            other_preview,
            recent,
        )
        # Mejor candidato cross-source
        _insert_article(
            temp_store,
            "EFE",
            "Argentina y Brasil firman acuerdo energético 2026 en cumbre",
            "https://efe.test/best",
            valid_best_preview,
            recent,
        )

        with closing(sqlite3.connect(temp_store.db_path)) as conn, conn:
            found = preview_matcher.buscar_match_en_db(
                conn.cursor(),
                "Argentina y Brasil firman acuerdo energético 2026",
                target_id,
                "ANRED",
                days_window=30,
                min_preview_len=100,
                min_score=0.25,
            )

        assert found == valid_best_preview

    def test_returns_none_for_few_keywords_no_match_or_schema_error(
        self, temp_store, monkeypatch, fixed_now
    ):
        monkeypatch.setattr(preview_matcher, "datetime", _make_fixed_datetime(fixed_now))
        with closing(sqlite3.connect(temp_store.db_path)) as conn, conn:
            assert (
                preview_matcher.buscar_match_en_db(conn.cursor(), "Energía", 1, "ANRED")
                is None
            )
            assert (
                preview_matcher.buscar_match_en_db(
                    conn.cursor(), "Tema completamente aislado 2026", 1, "ANRED"
                )
                is None
            )

        empty_conn = sqlite3.connect(":memory:")
        try:
            assert (
                preview_matcher.buscar_match_en_db(
                    empty_conn.cursor(), "Argentina Brasil acuerdo 2026", 1, "ANRED"
                )
                is None
            )
        finally:
            empty_conn.close()


# ── procesar_articulos ───────────────────────────────────────────────────────


class TestProcesarArticulos:
    def test_dry_run_does_not_persist_and_closes_connection(
        self, temp_store, monkeypatch, fixed_now
    ):
        monkeypatch.setattr(preview_matcher, "DB_PATH", temp_store.db_path)
        monkeypatch.setattr(preview_matcher, "datetime", _make_fixed_datetime(fixed_now))
        recent = fixed_now.strftime("%Y-%m-%d %H:%M:%S")
        candidate_preview = (
            "El ministerio anunció una nueva licitación ferroviaria con financiamiento federal "
            "para modernizar tres ramales metropolitanos este año."
        )

        target_id = _insert_article(
            temp_store,
            "ANRED",
            "Nueva licitación ferroviaria federal en 2026",
            "https://anred.test/rail",
            "",
            recent,
        )
        _insert_article(
            temp_store,
            "NA",
            "Nueva licitación ferroviaria federal en 2026",
            "https://na.test/rail",
            candidate_preview,
            recent,
        )

        closed_flags = []
        real_connect = sqlite3.connect

        class _TrackingConn:
            def __init__(self, conn):
                self._conn = conn

            def cursor(self):
                return self._conn.cursor()

            def commit(self):
                return self._conn.commit()

            def close(self):
                closed_flags.append(True)
                return self._conn.close()

        fake_sqlite = types.SimpleNamespace(
            connect=lambda path: _TrackingConn(real_connect(path)),
            Error=sqlite3.Error,
            OperationalError=sqlite3.OperationalError,
        )
        monkeypatch.setattr(preview_matcher, "sqlite3", fake_sqlite)

        results = preview_matcher.procesar_articulos([target_id], dry_run=True)

        assert results == {target_id: True}
        assert closed_flags == [True]
        assert _get_preview(temp_store, target_id) == ""

    def test_write_mode_updates_preview_and_handles_missing_and_existing(
        self, temp_store, monkeypatch, fixed_now
    ):
        monkeypatch.setattr(preview_matcher, "DB_PATH", temp_store.db_path)
        monkeypatch.setattr(preview_matcher, "datetime", _make_fixed_datetime(fixed_now))
        recent = fixed_now.strftime("%Y-%m-%d %H:%M:%S")
        candidate_preview = (
            "El ministerio anunció una nueva licitación ferroviaria con financiamiento federal "
            "para modernizar tres ramales metropolitanos este año."
        )
        existing_preview = "X" * 120

        target_id = _insert_article(
            temp_store,
            "ANRED",
            "Nueva licitación ferroviaria federal en 2026",
            "https://anred.test/rail-write",
            "",
            recent,
        )
        already_id = _insert_article(
            temp_store,
            "PAGINA12",
            "Nota ya enriquecida",
            "https://p12.test/full",
            existing_preview,
            recent,
        )
        unmatched_id = _insert_article(
            temp_store,
            "ANRED",
            "Crónica única sin paralelo posible en otras agencias",
            "https://anred.test/solo",
            "",
            recent,
        )
        _insert_article(
            temp_store,
            "NA",
            "Nueva licitación ferroviaria federal en 2026",
            "https://na.test/rail-write",
            candidate_preview,
            recent,
        )

        results = preview_matcher.procesar_articulos(
            [target_id, already_id, unmatched_id, 99999],
            dry_run=False,
        )

        assert results == {
            target_id: True,
            already_id: True,
            unmatched_id: False,
            99999: False,
        }
        assert _get_preview(temp_store, target_id) == candidate_preview
        assert _get_preview(temp_store, already_id) == existing_preview
        assert _get_preview(temp_store, unmatched_id) == ""

    def test_handles_sqlite_error(self, monkeypatch):
        def boom(path):
            raise sqlite3.OperationalError("locked")

        fake_sqlite = types.SimpleNamespace(
            connect=boom,
            Error=sqlite3.Error,
            OperationalError=sqlite3.OperationalError,
        )
        monkeypatch.setattr(preview_matcher, "sqlite3", fake_sqlite)
        assert preview_matcher.procesar_articulos([1, 2]) == {1: False, 2: False}


# ── main() ───────────────────────────────────────────────────────────────────


class TestMain:
    def test_main_dry_run_and_write_mode(
        self, temp_store, monkeypatch, fixed_now, capsys, caplog
    ):
        monkeypatch.setattr(preview_matcher, "DB_PATH", temp_store.db_path)
        monkeypatch.setattr(preview_matcher, "datetime", _make_fixed_datetime(fixed_now))
        recent = fixed_now.strftime("%Y-%m-%d %H:%M:%S")
        candidate_preview = (
            "La comisión bicameral aprobó el informe técnico sobre transporte ferroviario "
            "metropolitano con apoyo de distintas provincias."
        )
        target_id = _insert_article(
            temp_store,
            "ANRED",
            "Comisión bicameral aprueba informe sobre transporte ferroviario",
            "https://anred.test/bicameral",
            "",
            recent,
        )
        _insert_article(
            temp_store,
            "EFE",
            "Comisión bicameral aprueba informe sobre transporte ferroviario",
            "https://efe.test/bicameral",
            candidate_preview,
            recent,
        )

        caplog.set_level(logging.INFO)
        monkeypatch.setattr(
            sys,
            "argv",
            ["preview_matcher.py", "--dry-run", "--limit", "5"],
        )
        preview_matcher.main()
        captured = capsys.readouterr()

        assert "DRY-RUN" in caplog.text
        assert "RESUMEN FINAL" in caplog.text
        assert "Matches encontrados: 1" in caplog.text
        assert captured.out == ""
        assert _get_preview(temp_store, target_id) == ""

        caplog.clear()
        monkeypatch.setattr(
            sys,
            "argv",
            ["preview_matcher.py", "--inline", "--ids", str(target_id)],
        )
        preview_matcher.main()

        assert "Modo inline: 1 artículos" in caplog.text
        assert "Resultados: 1 matches, 0 sin match" in caplog.text
        assert _get_preview(temp_store, target_id) == candidate_preview

    def test_main_when_all_articles_already_enriched(
        self, temp_store, monkeypatch, fixed_now, caplog
    ):
        monkeypatch.setattr(preview_matcher, "DB_PATH", temp_store.db_path)
        recent = fixed_now.strftime("%Y-%m-%d %H:%M:%S")
        _insert_article(
            temp_store,
            "NA",
            "Nota completa",
            "https://na.test/complete",
            "Z" * 120,
            recent,
        )

        caplog.set_level(logging.INFO)
        monkeypatch.setattr(sys, "argv", ["preview_matcher.py", "--dry-run"])
        preview_matcher.main()

        assert "No hay nada que matchear" in caplog.text
