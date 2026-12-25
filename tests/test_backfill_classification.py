"""Tests para scripts/backfill_classification.py."""

from contextlib import closing
import json
import sqlite3

from informativo_raw.scripts import backfill_classification


def test_backfill_sin_pendientes(temp_store, monkeypatch, caplog):
    """Si no hay artículos con classification vacía, retorna sin modificar nada."""
    temp_store.save_article({
        "source": "ANRED",
        "title": "Nota ya clasificada",
        "url": "https://anred.org/clasificada",
        "preview": "Texto breve.",
        "classification": json.dumps({"geo": {"nivel": "pais"}}),
    })
    monkeypatch.setattr(backfill_classification, "DB_PATH", temp_store.db_path)

    with caplog.at_level("INFO", logger="backfill"):
        backfill_classification.main()

    assert "No hay artículos sin clasificar" in caplog.text


def test_backfill_clasifica_y_persiste_sin_doble_json(temp_store, monkeypatch, caplog):
    """Clasifica pendientes guardando JSON objeto válido (sin doble serialización) y tolera errores."""
    temp_store.save_article({
        "source": "ANRED",
        "title": "Vecinos de La Matanza reclaman mejoras",
        "url": "https://anred.org/1",
        "preview": "Asamblea en el barrio.",
        "classification": "{}",
    })
    temp_store.save_article({
        "source": "NA",
        "title": "Nota que falla al clasificar",
        "url": "https://na.com/2",
        "preview": "Contenido de prueba.",
        "classification": "{}",
    })
    with closing(sqlite3.connect(temp_store.db_path)) as conn, conn:
        conn.execute(
            "INSERT INTO articles (source, title, url, preview, classification) "
            "VALUES (?, ?, ?, ?, NULL)",
            ("FARCO", "Nota con NULL", "https://farco.org/3", "Texto."),
        )

    def _fake_classify(row):
        if row["source"] == "NA":
            raise RuntimeError("boom")
        return json.dumps({"geo": {"nivel": "partido", "partido": "La Matanza"}, "topic": {}})

    monkeypatch.setattr(backfill_classification, "DB_PATH", temp_store.db_path)
    monkeypatch.setattr(backfill_classification, "classify_article", _fake_classify)

    with caplog.at_level("INFO", logger="backfill"):
        backfill_classification.main()

    arts = {a["url"]: a for a in temp_store.get_articles(limit=10, fields="full")}
    parsed = json.loads(arts["https://anred.org/1"]["classification"])
    assert isinstance(parsed, dict)
    assert parsed["geo"]["partido"] == "La Matanza"
    parsed_null = json.loads(arts["https://farco.org/3"]["classification"])
    assert isinstance(parsed_null, dict)
    assert arts["https://na.com/2"]["classification"] == "{}"
    assert "Clasificados OK:  2" in caplog.text
    assert "Errores:          1" in caplog.text
