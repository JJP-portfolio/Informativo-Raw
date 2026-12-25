"""Tests para query.py — CLI de consulta contra SqliteStore real."""

import json
import sqlite3
from contextlib import closing
from unittest.mock import patch

from informativo_raw.query import _source_group, main
from informativo_raw.storage.sqlite_store import SqliteStore


def _seed(store: SqliteStore, rows: list[dict]) -> list[dict]:
    """Inserta artículos con scraped_at explícito y devuelve las filas con id."""
    inserted = []
    with closing(sqlite3.connect(store.db_path)) as conn, conn:
        for row in rows:
            cur = conn.execute(
                """
                INSERT INTO articles (source, title, url, preview, category, published_at, scraped_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    row["source"],
                    row["title"],
                    row["url"],
                    row.get("preview"),
                    row.get("category", ""),
                    row.get("published_at", ""),
                    row["scraped_at"],
                ),
            )
            inserted.append({**row, "id": cur.lastrowid})
        conn.commit()
    return inserted


def _run_query(monkeypatch, db_path: str, argv: list[str], capsys):
    monkeypatch.setattr("informativo_raw.query.DB_PATH", db_path)
    with patch("sys.argv", ["query.py", *argv]):
        main()
    return capsys.readouterr().out


class TestSourceGroup:
    """Tests para _source_group()."""

    def test_international(self):
        assert _source_group("AP") == "international"
        assert _source_group("EFE") == "international"
        assert _source_group("ALJAZEERA") == "international"

    def test_community_incluye_zo_y_comunitarias(self):
        assert _source_group("LACIUDAD") == "community"
        assert _source_group("UNMEDIO") == "community"
        assert _source_group("ANRED") == "community"
        assert _source_group("LAVACA") == "community"
        assert _source_group("FARCO") == "community"

    def test_mainstream(self):
        assert _source_group("NA") == "mainstream"
        assert _source_group("CLARIN") == "mainstream"
        assert _source_group("UNKNOWN") == "mainstream"


class TestMainCli:
    """Tests end-to-end para main() con temp_store real y capsys."""

    def test_default_y_json_output(self, temp_store, monkeypatch, capsys):
        _seed(temp_store, [
            {
                "source": "NA", "title": "Noticia Argentina",
                "url": "https://ejemplo.test/1",
                "preview": "Esto es un preview largo de prueba",
                "category": "POL", "scraped_at": "2026-06-29 10:00:00",
            },
            {
                "source": "AP", "title": "International News",
                "url": "https://ejemplo.test/2",
                "preview": "A shorter preview",
                "category": "INT", "scraped_at": "2026-06-29 09:00:00",
            },
            {
                "source": "ANRED", "title": "Noticia Comunitaria",
                "url": "https://ejemplo.test/3",
                "preview": "",
                "category": "SOC", "scraped_at": "2026-06-28 15:00:00",
            },
        ])

        out_text = _run_query(monkeypatch, temp_store.db_path, [], capsys)
        assert "Noticia Argentina" in out_text
        assert "International News" in out_text
        assert "3 articles" in out_text

        out_json = _run_query(monkeypatch, temp_store.db_path, ["--json"], capsys)
        data = json.loads(out_json)
        assert [row["source"] for row in data] == ["NA", "AP", "ANRED"]
        assert [row["group"] for row in data] == ["mainstream", "international", "community"]

    def test_source_limit_y_offset(self, temp_store, monkeypatch, capsys):
        _seed(temp_store, [
            {
                "source": "NA", "title": f"NA {i}",
                "url": f"https://ejemplo.test/na-{i}",
                "preview": "Preview", "scraped_at": f"2026-06-29 10:0{i}:00",
            }
            for i in range(4)
        ] + [
            {
                "source": "CLARIN", "title": "Otro medio",
                "url": "https://ejemplo.test/clarin",
                "preview": "Preview", "scraped_at": "2026-06-29 11:00:00",
            },
        ])

        out = _run_query(
            monkeypatch, temp_store.db_path,
            ["--source", "NA", "--limit", "2", "--offset", "1", "--json"],
            capsys,
        )
        data = json.loads(out)
        assert [row["title"] for row in data] == ["NA 2", "NA 1"]

    def test_id_usa_get_articles_by_ids_y_devuelve_url(self, temp_store, monkeypatch, capsys):
        seeded = _seed(temp_store, [
            {
                "source": "NA", "title": "Uno",
                "url": "https://ejemplo.test/uno",
                "preview": "Prev 1", "scraped_at": "2026-06-29 10:00:00",
            },
            {
                "source": "AP", "title": "Dos",
                "url": "https://ejemplo.test/dos",
                "preview": "Prev 2", "scraped_at": "2026-06-29 09:00:00",
            },
        ])
        target = seeded[1]

        with patch.object(
            SqliteStore,
            "get_articles_by_ids",
            wraps=temp_store.get_articles_by_ids,
        ) as spy_by_ids:
            out = _run_query(
                monkeypatch, temp_store.db_path,
                ["--id", str(target["id"]), "--json"],
                capsys,
            )

        spy_by_ids.assert_called_once()
        data = json.loads(out)
        assert len(data) == 1
        assert data[0]["id"] == target["id"]
        assert data[0]["url"] == "https://ejemplo.test/dos"

    def test_search_filtra_antes_de_truncar_a_limit(self, temp_store, monkeypatch, capsys):
        rows = [
            {
                "source": "NA", "title": f"Relleno reciente {i}",
                "url": f"https://ejemplo.test/fill-{i}",
                "preview": "Texto sin término buscado",
                "scraped_at": f"2026-06-29 12:{i:02d}:00",
            }
            for i in range(12)
        ]
        rows.append({
            "source": "NA", "title": "Hallazgo antiguo sobre litio",
            "url": "https://ejemplo.test/litio",
            "preview": None,
            "scraped_at": "2026-06-20 08:00:00",
        })
        _seed(temp_store, rows)

        out = _run_query(
            monkeypatch, temp_store.db_path,
            ["--search", "litio", "--limit", "5", "--json"],
            capsys,
        )
        data = json.loads(out)
        assert [row["title"] for row in data] == ["Hallazgo antiguo sobre litio"]

    def test_group_community_incluye_comunitarias_y_filtra_antes_de_limit(
        self, temp_store, monkeypatch, capsys,
    ):
        rows = [
            {
                "source": "NA", "title": f"Mainstream {i}",
                "url": f"https://ejemplo.test/ms-{i}",
                "preview": "Prev", "scraped_at": f"2026-06-29 12:{i:02d}:00",
            }
            for i in range(12)
        ]
        rows.extend([
            {
                "source": "ANRED", "title": "Nota de ANRed",
                "url": "https://ejemplo.test/anred",
                "preview": "Prev", "scraped_at": "2026-06-28 10:00:00",
            },
            {
                "source": "UNMEDIO", "title": "Nota de Morón",
                "url": "https://ejemplo.test/unmedio",
                "preview": "Prev", "scraped_at": "2026-06-28 09:00:00",
            },
        ])
        _seed(temp_store, rows)

        out = _run_query(
            monkeypatch, temp_store.db_path,
            ["--group", "community", "--limit", "5", "--json"],
            capsys,
        )
        data = json.loads(out)
        assert [row["source"] for row in data] == ["ANRED", "UNMEDIO"]

    def test_min_preview_filtra_antes_de_truncar_a_limit(
        self, temp_store, monkeypatch, capsys,
    ):
        rows = [
            {
                "source": "NA", "title": f"Corto {i}",
                "url": f"https://ejemplo.test/short-{i}",
                "preview": "corto",
                "scraped_at": f"2026-06-29 12:{i:02d}:00",
            }
            for i in range(12)
        ]
        rows.append({
            "source": "NA", "title": "Largo antiguo",
            "url": "https://ejemplo.test/long",
            "preview": "A" * 80,
            "scraped_at": "2026-06-21 08:00:00",
        })
        _seed(temp_store, rows)

        out = _run_query(
            monkeypatch, temp_store.db_path,
            ["--min-preview", "50", "--limit", "5", "--json"],
            capsys,
        )
        data = json.loads(out)
        assert [row["title"] for row in data] == ["Largo antiguo"]

    def test_sources_stats_y_preview(self, temp_store, monkeypatch, capsys):
        _seed(temp_store, [
            {
                "source": "ANRED", "title": "Comunitaria",
                "url": "https://ejemplo.test/a",
                "preview": "Resumen visible con --preview",
                "scraped_at": "2026-06-29 10:00:00",
            },
            {
                "source": "AP", "title": "Cable",
                "url": "https://ejemplo.test/b",
                "preview": "World brief",
                "scraped_at": "2026-06-29 09:00:00",
            },
        ])

        out_sources = _run_query(monkeypatch, temp_store.db_path, ["--sources", "--json"], capsys)
        sources = {row["key"]: row for row in json.loads(out_sources)}
        assert sources["ANRED"]["group"] == "community"
        assert sources["ANRED"]["count"] == 1
        assert sources["AP"]["group"] == "international"

        out_stats = _run_query(monkeypatch, temp_store.db_path, ["--stats", "--json"], capsys)
        stats = json.loads(out_stats)
        assert stats["total"] == 2
        assert stats["groups"]["community"] == 1
        assert stats["groups"]["international"] == 1

        out_prev = _run_query(monkeypatch, temp_store.db_path, ["--preview"], capsys)
        assert "Resumen visible con --preview" in out_prev
