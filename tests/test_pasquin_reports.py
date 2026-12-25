"""Tests de reportes operativos de cobertura y calidad del pasquín."""

import json
import sqlite3
from contextlib import closing

from informativo_raw.pasquin_reports import _do_coverage_report, _do_quality_report


# ── _do_coverage_report ──────────────────────────────────────────────────


def test_coverage_report_empty_human_and_json(capsys):
    _do_coverage_report([], as_json=False)
    assert capsys.readouterr().out.strip() == "No hay artículos para analizar."

    _do_coverage_report([], as_json=True)
    payload = json.loads(capsys.readouterr().out)
    assert payload == {"report_type": "coverage", "error": "No hay artículos para analizar."}


def test_coverage_report_json_groups_multi_and_single_sources(capsys, make_article):
    articles = [
        make_article(
            id=1,
            source="ANRED",
            title="Paro general de transporte convocado por gremios en todo el país",
            preview="Los sindicatos del transporte confirmaron un paro general nacional.",
        ),
        make_article(
            id=2,
            source="LAVACA",
            title="Paro general de transporte convocado por gremios en todo el país hoy",
            preview="Gremios del transporte convocan a una jornada de paro general nacional.",
        ),
        make_article(
            id=3,
            source="UNMEDIO",
            title="Obra hidráulica avanza en barrios del partido de Morón",
            preview="Se completaron desagües pluviales en tres calles céntricas de Morón.",
        ),
    ]

    _do_coverage_report(articles, as_json=True)
    payload = json.loads(capsys.readouterr().out)

    assert payload["report_type"] == "coverage"
    assert payload["total_articles"] == 3
    assert payload["total_clusters"] == 2
    assert payload["summary"] == {
        "multi_source_count": 1,
        "single_source_count": 1,
        "max_cluster_size": 2,
        "pct_multi_source": 50.0,
    }
    assert sorted(payload["multi_source"][0]["sources"]) == ["ANRED", "LAVACA"]
    assert sorted(payload["multi_source"][0]["article_ids"]) == [1, 2]
    assert payload["single_source"][0]["id"] == 3
    assert payload["single_source"][0]["source"] == "UNMEDIO"


def test_coverage_report_human_truncates_single_source_list(capsys, make_article):
    unique_topics = [
        "Astronomía descubre exoplaneta helado cerca de constelación boreal",
        "Arqueología rescata cerámica antigua en excavación patagónica",
        "Física cuántica valida experimento óptico en laboratorio europeo",
        "Botánica cataloga orquídea silvestre en selva misionera",
        "Geología registra nuevo acuífero profundo bajo meseta árida",
        "Oceanografía mide corriente polar con boyas satelitales",
        "Paleontología exhuma fósil marino en acantilado chubutense",
        "Metodología docente incorpora talleres de huerta escolar",
        "Orquesta juvenil interpreta sinfonía clásica en anfiteatro",
        "Biblioteca popular digitaliza archivo histórico ferroviario",
        "Carpintería cooperativa fabrica mobiliario para hospitales",
        "Apicultura orgánica mejora exportación de miel chaqueña",
        "Astilleros locales botan remolcador eléctrico experimental",
        "Observatorio vial instala sensores solares en rutas rurales",
        "Editorial independiente lanza colección de crónica urbana",
        "Museo provincial inaugura muestra sobre fotografía analógica",
        "Coro comunitario recorre escuelas secundarias del interior",
    ]
    articles = [
        make_article(
            id=1,
            source="ANRED",
            title="Paro general de transporte convocado por gremios en todo el país",
            preview="Los sindicatos del transporte confirmaron un paro general nacional.",
        ),
        make_article(
            id=2,
            source="FARCO",
            title="Paro general de transporte convocado por gremios en todo el país hoy",
            preview="Gremios del transporte convocan a una jornada de paro general nacional.",
        ),
    ]
    for idx, topic in enumerate(unique_topics, start=10):
        articles.append(
            make_article(
                id=idx,
                source=f"SRC{idx}",
                title=topic,
                preview=topic,
            )
        )

    _do_coverage_report(articles, as_json=False)
    out = capsys.readouterr().out

    assert "REPORTE DE COBERTURA CROSS-SOURCE" in out
    assert "TEMAS CON MÚLTIPLES FUENTES (1)" in out
    assert "2 artículos (2 fuentes):" in out
    assert "TEMAS SIN COBERTURA CRUZADA (17)" in out
    assert "… y 2 más" in out
    assert "Total: 1 multifuente + 17 fuente única = 18 grupos" in out


# ── _do_quality_report ───────────────────────────────────────────────────


def test_quality_report_empty_db_and_out_of_window(capsys, temp_store, make_article):
    _do_quality_report(temp_store, hours=24, as_json=False)
    assert capsys.readouterr().out.strip() == "No hay artículos en las últimas 24 horas."

    _do_quality_report(temp_store, hours=24, as_json=True)
    payload = json.loads(capsys.readouterr().out)
    assert payload == {"report_type": "quality", "error": "No hay artículos en las últimas 24 horas."}

    # Un artículo antiguo fuera de la ventana sigue dando total == 0
    old_art = make_article(source="ANRED", title="Nota fuera de ventana temporal")
    temp_store.save_article(old_art)
    with closing(sqlite3.connect(temp_store.db_path)) as conn, conn:
        conn.execute("UPDATE articles SET scraped_at = datetime('now', '-200 hours')")
        conn.commit()

    _do_quality_report(temp_store, hours=72, as_json=True)
    payload_old = json.loads(capsys.readouterr().out)
    assert payload_old == {"report_type": "quality", "error": "No hay artículos en las últimas 72 horas."}


def test_quality_report_populated_store_json_and_human(capsys, temp_store, make_article):
    # 16 fuentes distintas + 1 artículo extra en SRC00 para probar top 15 y "… y 1 fuentes más".
    unique_topics = [
        "Paro general de transporte convocado por gremios en todo el país",
        "Paro general de transporte convocado por gremios en todo el país hoy",
        "Astronomía descubre exoplaneta helado cerca de constelación boreal",
        "Arqueología rescata cerámica antigua en excavación patagónica",
        "Física cuántica valida experimento óptico en laboratorio europeo",
        "Botánica cataloga orquídea silvestre en selva misionera",
        "Geología registra nuevo acuífero profundo bajo meseta árida",
        "Oceanografía mide corriente polar con boyas satelitales",
        "Paleontología exhuma fósil marino en acantilado chubutense",
        "Metodología docente incorpora talleres de huerta escolar",
        "Orquesta juvenil interpreta sinfonía clásica en anfiteatro",
        "Biblioteca popular digitaliza archivo histórico ferroviario",
        "Carpintería cooperativa fabrica mobiliario para hospitales",
        "Apicultura orgánica mejora exportación de miel chaqueña",
        "Astilleros locales botan remolcador eléctrico experimental",
        "Observatorio vial instala sensores solares en rutas rurales",
        "Editorial independiente lanza colección de crónica urbana",
    ]
    articles = []
    for idx, topic in enumerate(unique_topics):
        src = "SRC00" if idx == 16 else f"SRC{idx:02d}"
        preview = topic if idx < 10 else "breve"
        articles.append(
            make_article(
                source=src,
                title=topic,
                preview=preview,
                classification='{"section":"NACIONALES"}' if idx < 8 else "{}",
                author="Redacción" if idx < 5 else "",
            )
        )
    saved, skipped = temp_store.save_many(articles)
    assert (saved, skipped) == (17, 0)

    _do_quality_report(temp_store, hours=72, as_json=True)
    payload = json.loads(capsys.readouterr().out)

    assert payload["report_type"] == "quality"
    assert payload["period_hours"] == 72
    assert payload["total_articles"] == 17
    assert payload["preview"] == {"with_preview": 10, "pct": 58.8}
    assert payload["classification"] == {"classified": 8, "pct": 47.1}
    assert payload["author"] == {"with_author": 5, "pct": 29.4}
    assert payload["cross_source_coverage"]["multi_source_topics"] == 1
    assert payload["cross_source_coverage"]["max_cluster_size"] == 2
    assert len(payload["top_sources"]) == 15
    assert payload["top_sources"][0] == {"source": "SRC00", "count": 2, "pct": 11.8}

    _do_quality_report(temp_store, hours=72, as_json=False)
    out = capsys.readouterr().out

    assert "REPORTE DE CALIDAD DE DATOS" in out
    assert "Total artículos: 17" in out
    assert "Preview:         10/17 (59%)" in out
    assert "Clasificación:     8/17 (47%)" in out
    assert "Autor:             5/17 (29%)" in out
    assert "TOP 15 FUENTES ACTIVAS" in out
    assert "SRC00" in out
    assert "… y 1 fuentes más" in out
    assert "█" in out
    assert "░" in out
