"""Operational reports for pasquin data quality and coverage."""

import json
import sqlite3


def _do_coverage_report(articles: list[dict], as_json: bool = False):
    """Genera un reporte de cobertura cross-source.
    
    Muestra clusters de noticias ordenados por cantidad de fuentes,
    para que el usuario pueda ver qué temas tienen más cobertura
    y decidir qué incluir en el noticiero.
    """
    if not articles:
        msg = "No hay artículos para analizar."
        if as_json:
            print(json.dumps({"report_type": "coverage", "error": msg}))
        else:
            print(msg)
        return

    from informativo_raw.dedup_engine import cluster_articles, merge_cluster
    clusters = cluster_articles(articles)
    merged = [merge_cluster(c) for c in clusters]

    multi = [m for m in merged if m.get("_merged") and m.get("_cluster_size", 1) > 1]
    single = [m for m in merged if not m.get("_merged")]

    multi.sort(key=lambda x: x["_cluster_size"], reverse=True)
    single.sort(key=lambda x: x.get("id", 0), reverse=True)

    if as_json:
        data = {
            "report_type": "coverage",
            "total_articles": len(articles),
            "total_clusters": len(merged),
            "multi_source": [
                {
                    "title": (m.get("title") or "").strip()[:120],
                    "cluster_size": m["_cluster_size"],
                    "sources": m.get("_cluster_sources", []),
                    "article_ids": m.get("_cluster_ids", []),
                }
                for m in multi
            ],
            "single_source": [
                {
                    "id": s.get("id"),
                    "title": (s.get("title") or "").strip()[:120],
                    "source": s.get("source", "?"),
                }
                for s in single
            ],
            "summary": {
                "multi_source_count": len(multi),
                "single_source_count": len(single),
                "max_cluster_size": max((m["_cluster_size"] for m in multi), default=0),
                "pct_multi_source": round(len(multi) / len(merged) * 100, 1) if merged else 0,
            },
        }
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return

    print(f"\n{'=' * 60}")
    print(f"📊 REPORTE DE COBERTURA CROSS-SOURCE")
    print(f"{'=' * 60}")

    if multi:
        print(f"\n{'─' * 50}")
        print(f"🔥 TEMAS CON MÚLTIPLES FUENTES ({len(multi)})")
        print(f"{'─' * 50}")
        for i, m in enumerate(multi, 1):
            titulo = (m.get("title") or "").strip()[:90]
            n_articulos = m["_cluster_size"]
            n_sources = len(m.get("_cluster_sources", []))
            sources = ", ".join(m.get("_cluster_sources", []))
            ids = m.get("_cluster_ids", [])
            ids_str = ", ".join(str(i) for i in ids)
            print(f"\n  {i:>2}. 🔗 {n_articulos} artículos ({n_sources} fuentes):")
            print(f"      {titulo}")
            print(f"      Fuentes: {sources}")
            print(f"      IDs: {ids_str}")

    if single:
        print(f"\n{'─' * 50}")
        print(f"📌 TEMAS SIN COBERTURA CRUZADA ({len(single)})")
        print(f"{'─' * 50}")
        for i, s in enumerate(single[:15], 1):
            titulo = (s.get("title") or "").strip()[:90]
            source = s.get("source", "?")
            aid = s.get("id", "?")
            print(f"  {i:>2}. [{source:<12}] {titulo} (ID: {aid})")
        if len(single) > 15:
            print(f"  … y {len(single) - 15} más")

    print(f"\n{'=' * 60}")
    print(f"Total: {len(multi)} multifuente + {len(single)} fuente única = {len(merged)} grupos")
    print(f"{'=' * 60}")


def _do_quality_report(store, hours: int = 72, as_json: bool = False):
    """Reporte de calidad de datos en la base.
    
    Muestra métricas sobre previews, clasificación, fuentes activas,
    y otros indicadores de salud del pipeline.
    """
    import sqlite3
    from contextlib import closing

    window_param = f"-{int(hours)} hours"
    with closing(sqlite3.connect(store.db_path)) as conn:
        conn.row_factory = sqlite3.Row

        # Total en el período
        total = conn.execute(
            "SELECT COUNT(*) as c FROM articles WHERE scraped_at >= datetime('now', ?)",
            (window_param,),
        ).fetchone()["c"]

        if total == 0:
            msg = "No hay artículos en las últimas %d horas." % hours
            if as_json:
                print(json.dumps({"report_type": "quality", "error": msg}))
            else:
                print(msg)
            return

        # Con preview bueno
        with_preview = conn.execute(
            "SELECT COUNT(*) as c FROM articles WHERE scraped_at >= datetime('now', ?) AND preview != '' AND preview IS NOT NULL AND length(preview) > 50",
            (window_param,),
        ).fetchone()["c"]

        # Con clasificación
        classified = conn.execute(
            "SELECT COUNT(*) as c FROM articles WHERE scraped_at >= datetime('now', ?) AND classification != '{}' AND classification != '' AND classification IS NOT NULL",
            (window_param,),
        ).fetchone()["c"]


        # Con author
        with_author = conn.execute(
            "SELECT COUNT(*) as c FROM articles WHERE scraped_at >= datetime('now', ?) AND author != '' AND author IS NOT NULL",
            (window_param,),
        ).fetchone()["c"]

        # Fuentes únicas activas
        fuentes = conn.execute(
            "SELECT source, COUNT(*) as cnt FROM articles WHERE scraped_at >= datetime('now', ?) GROUP BY source ORDER BY cnt DESC",
            (window_param,),
        ).fetchall()

        # Artículos por hora (tasa de scraping)
        por_hora = conn.execute(
            "SELECT ROUND(COUNT(*) * 1.0 / ?, 1) as rate FROM articles WHERE scraped_at >= datetime('now', ?)",
            (max(hours, 1), window_param),
        ).fetchone()["rate"]

    # Cobertura cross-source
    from informativo_raw.dedup_engine import cluster_articles
    store_articles = store.get_articles(limit=300, fields="full", hours=hours)
    clusters = cluster_articles(store_articles) if store_articles else []
    multi_count = sum(1 for c in clusters if len(c) > 1)
    max_cluster = max((len(c) for c in clusters), default=0)

    pct_preview = with_preview / total if total > 0 else 0
    pct_class = classified / total if total > 0 else 0
    pct_author = with_author / total if total > 0 else 0
    pct_multi = multi_count / len(clusters) * 100 if clusters else 0

    if as_json:
        data = {
            "report_type": "quality",
            "period_hours": hours,
            "total_articles": total,
            "rate_per_hour": por_hora,
            "preview": {"with_preview": with_preview, "pct": round(pct_preview * 100, 1)},
            "classification": {"classified": classified, "pct": round(pct_class * 100, 1)},
            "author": {"with_author": with_author, "pct": round(pct_author * 100, 1)},
            "cross_source_coverage": {
                "multi_source_topics": multi_count,
                "single_source_topics": len(clusters) - multi_count,
                "max_cluster_size": max_cluster,
                "pct_multi_source": round(pct_multi, 1),
            },
            "top_sources": [
                {"source": row["source"], "count": row["cnt"], "pct": round(row["cnt"] / total * 100, 1)}
                for row in fuentes[:15]
            ],
        }
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return

    print(f"\n{'=' * 60}")
    print(f"📈 REPORTE DE CALIDAD DE DATOS")
    print(f"{'=' * 60}")
    print(f"  Período:        últimas {hours} horas")
    print(f"  Total artículos: {total}")
    print(f"  Tasa:            {por_hora} arts/hora")
    print()

    # Barras de progreso visuales
    def bar(pct: float, width: int = 30) -> str:
        filled = int(pct * width)
        return "█" * filled + "░" * (width - filled)

    print(f"  📝 Preview:       {with_preview:>4}/{total} ({pct_preview*100:.0f}%)  {bar(pct_preview)}")
    print(f"  🏷️ Clasificación:  {classified:>4}/{total} ({pct_class*100:.0f}%)  {bar(pct_class)}")
    print(f"  ✍️ Autor:          {with_author:>4}/{total} ({pct_author*100:.0f}%)  {bar(pct_author)}")

    # Cobertura
    print(f"\n  🔗 Cobertura cruzada: {multi_count} temas con múltiples fuentes "
          f"(máx {max_cluster} fuentes, {pct_multi:.0f}% del total)")
    print(f"  📌 Temas fuente única: {len(clusters) - multi_count}")

    # Top fuentes
    print(f"\n  {'─' * 40}")
    print(f"  TOP 15 FUENTES ACTIVAS")
    print(f"  {'─' * 40}")
    for row in fuentes[:15]:
        source = row["source"]
        cnt = row["cnt"]
        pct = cnt / total * 100 if total > 0 else 0
        print(f"  {source:<20} {cnt:>4} art. ({pct:>5.1f}%)")

    if len(fuentes) > 15:
        print(f"  … y {len(fuentes) - 15} fuentes más")

    print(f"\n  {'=' * 60}")

