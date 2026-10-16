"""Article pool selection and diversification for pasquin generation."""

import sqlite3
from datetime import datetime

from informativo_raw.config import DB_PATH
from informativo_raw.filter_engine import SQL_URL_EXCLUDE
from informativo_raw.source_policy import (
    TIER_CABLES_EN, TIER_CABLES_ES, TIER_COMUNITARIAS, TIER_FACTCHECK,
    TIER_INFOBAE, TIER_MAINSTREAM, TIER_SECUNDARIAS, TIER_ZO,
    grupo_economico, max_por_grupo, tier_de_fuente,
)
from informativo_raw.storage.sqlite_store import SqliteStore

FUENTES_LOCALES = TIER_ZO | TIER_COMUNITARIAS

def _seleccion_diversa(articles: list[dict], cupo: int) -> list[dict]:
    """Selecciona artículos diversiicando por grupo económico.
    
    En vez de round-robin por fuente individual, agrupa por grupo económico
    (Clarín, C5N, Perfil, etc.). Cada grupo tiene un cupo máximo (default 2,
    Infobae 1). Fuentes independientes son su propio grupo.
    
    Args:
        articles: Lista de artículos
        cupo: Máximo total a seleccionar
    Returns:
        Lista con diversidad de grupos
    """
    if cupo <= 0 or not articles:
        return []
    
    # 1. Agrupar por grupo económico
    por_grupo: dict[str, list[dict]] = {}
    for a in articles:
        grp = grupo_economico(a.get("source", "?"))
        por_grupo.setdefault(grp, []).append(a)
    
    # 2. Ordenar artículos dentro de cada grupo por calidad (preview length)
    for grp in por_grupo:
        por_grupo[grp].sort(key=lambda x: len(x.get("preview", "") or ""), reverse=True)
    
    # 3. Ordenar grupos por tier (mejor tier de cualquier fuente del grupo)
    def _mejor_tier(grp: str) -> int:
        srcs = {a.get("source", "?") for a in por_grupo[grp]}
        return min(tier_de_fuente(s) for s in srcs) if srcs else 9
    
    orden = sorted(por_grupo.keys(), key=lambda g: (_mejor_tier(g), g))
    
    # 4. Round-robin por grupo
    llevo: dict[str, int] = {}
    resultado: list[dict] = []
    
    while len(resultado) < cupo:
        hubo_avance = False
        for grp in orden:
            if len(resultado) >= cupo:
                break
            # Usar el primer source del grupo para determinar el límite
            src_ejemplo = por_grupo[grp][0].get("source", "?")
            max_g = max_por_grupo(src_ejemplo)
            if llevo.get(grp, 0) >= max_g:
                continue
            idx = llevo.get(grp, 0)
            if idx < len(por_grupo[grp]):
                resultado.append(por_grupo[grp][idx])
                llevo[grp] = idx + 1
                hubo_avance = True
        if not hubo_avance:
            break
    
    return resultado


def fetch_latest_articles(limit: int, exclude_ids: set[int] | None = None,
                          ref_date: str | None = None,
                          alt_first: bool = False, *, article_validator) -> list[dict]:
    """Fetch latest articles, optionally using ref_date como referencia temporal
    (formato YYYY-MM-DD). Si no se pasa ref_date, usa la fecha actual.
    
    Args:
        alt_first: Si True, prioriza fuentes comunitarias/alternativas sobre cables mainstream.
    """
    store = SqliteStore(DB_PATH)
    exclude_set = exclude_ids or set()
    ref_date = ref_date or datetime.now().strftime("%Y-%m-%d")

    def _fetch_pool_for_sources(sources: set, pool_limit: int, days: int = 1) -> list[dict]:
        if not sources:
            return []
        with sqlite3.connect(DB_PATH) as conn:
            conn.row_factory = sqlite3.Row
            placeholders = ",".join("?" for _ in sources)
            query = f"""
                SELECT * FROM articles
                WHERE {SQL_URL_EXCLUDE}
                  AND DATE(scraped_at) >= DATE('{ref_date}', '-{days} day')
                  AND UPPER(source) IN ({placeholders})
                ORDER BY scraped_at DESC
                LIMIT ?
            """
            cur = conn.execute(query, [*sources, pool_limit])
            return [dict(row) for row in cur.fetchall()]

    # Fetch separado por grupo: cada grupo tiene su propio pool
    cables_es_raw = _fetch_pool_for_sources(TIER_CABLES_ES, max(limit, 10))
    mainstream_raw = _fetch_pool_for_sources(TIER_MAINSTREAM, limit * 3)
    cables_en_raw = _fetch_pool_for_sources(TIER_CABLES_EN, max(limit, 10))
    # Locales (ZO + comunitarias) con ventana 48h (publican menos frecuente)
    locales_raw = _fetch_pool_for_sources(FUENTES_LOCALES, limit * 3, days=2)
    factchecks_raw = _fetch_pool_for_sources(TIER_FACTCHECK, limit)
    infobae_raw = _fetch_pool_for_sources(TIER_INFOBAE, limit)
    secundarias_raw = _fetch_pool_for_sources(TIER_SECUNDARIAS, limit)

    if exclude_set:
        def _exclude(arts):
            return [a for a in arts if a["id"] not in exclude_set]
        cables_es_raw = _exclude(cables_es_raw)
        mainstream_raw = _exclude(mainstream_raw)
        cables_en_raw = _exclude(cables_en_raw)
        locales_raw = _exclude(locales_raw)
        factchecks_raw = _exclude(factchecks_raw)
        infobae_raw = _exclude(infobae_raw)
        secundarias_raw = _exclude(secundarias_raw)

    def validar_lista(arts, check_fem=False):
        return [a for a in arts if article_validator(a, check_femicidio=check_fem)]

    cables_es_v = validar_lista(cables_es_raw)
    mainstream_v = validar_lista(mainstream_raw)
    cables_en_v = validar_lista(cables_en_raw)
    locales_v = validar_lista(locales_raw)
    factchecks_v = validar_lista(factchecks_raw)
    infobae_v = validar_lista(infobae_raw)
    secundarias_v = validar_lista(secundarias_raw)

    result = []
    cupo_total = limit

    if alt_first:
        # ── Modo alternativo: comunitarias primero, después cables, después mainstream ──
        
        # 1. Locales (ZO + comunitarias) — prioridad ABSOLUTA, cupo generoso
        if locales_v:
            cupo_locales = min(8, len(locales_v), cupo_total)
            result.extend(_seleccion_diversa(locales_v, cupo=cupo_locales))
        
        # 2. Cables español (hasta 2)
        if len(result) < cupo_total and cables_es_v:
            cupo_cables_es = min(2, len(cables_es_v), cupo_total - len(result))
            result.extend(_seleccion_diversa(cables_es_v, cupo=cupo_cables_es))
        
        # 3. Mainstream argentino
        if len(result) < cupo_total and mainstream_v:
            cupo_main = min(len(mainstream_v), cupo_total - len(result))
            result.extend(_seleccion_diversa(mainstream_v, cupo=cupo_main))
        
        # 4. Fact-check (hasta 1)
        if len(result) < cupo_total and factchecks_v:
            result.append(factchecks_v[0])
        
        # 5. Cables inglés (hasta 1, solo relleno)
        if len(result) < cupo_total and cables_en_v:
            cupo_en = min(1, len(cables_en_v), cupo_total - len(result))
            result.extend(_seleccion_diversa(cables_en_v, cupo=cupo_en))
    
    else:
        # ── Modo normal: cables → locales → mainstream ──

        # 1. Cables español (prioridad máxima, hasta 3)
        cupo_cables_es = min(3, len(cables_es_v))
        result.extend(_seleccion_diversa(cables_es_v, cupo=cupo_cables_es))

        # 2. Locales (ZO + comunitarias) — prioridad antes que mainstream
        if len(result) < cupo_total and locales_v:
            cupo_locales = min(5, len(locales_v), max(2, cupo_total - len(result)))
            result.extend(_seleccion_diversa(locales_v, cupo=cupo_locales))

        # 3. Mainstream argentino
        cupo_main = min(len(mainstream_v), cupo_total - len(result))
        result.extend(_seleccion_diversa(mainstream_v, cupo=cupo_main))

        # 4. Fact-check (hasta 1)
        if len(result) < cupo_total and factchecks_v:
            result.append(factchecks_v[0])

        # 5. Infobae (máx 1)
        if len(result) < cupo_total and infobae_v:
            result.append(infobae_v[0])

        # 6. Cables inglés (hasta 2, solo relleno — prioridad menor)
        if len(result) < cupo_total and cables_en_v:
            cupo_en = min(2, len(cables_en_v), cupo_total - len(result))
            result.extend(_seleccion_diversa(cables_en_v, cupo=cupo_en))

        # 7. Secundarias (hasta 1)
        if len(result) < cupo_total and secundarias_v:
            cupo_sec = min(1, len(secundarias_v), cupo_total - len(result))
            result.extend(secundarias_v[:cupo_sec])

        # 8. Relleno con mainstream extra
        if len(result) < cupo_total:
            resto = [a for a in mainstream_v if a not in result]
            result.extend(_seleccion_diversa(resto, cupo=cupo_total - len(result)))

    # Clima: buscar uno si no hay
    clima_keywords = ["pronóstico", "pronostico", "smn", "servicio meteorológico", "pronóstico del tiempo", "clima en"]
    tiene_clima = any(
        any(kw in (a.get("title", "") + " " + a.get("preview", "")).lower()
            for kw in clima_keywords)
        for a in result
    )
    if not tiene_clima:
        clima_arts = store.get_articles(limit=300)
        for a in clima_arts:
            texto = (a.get("title", "") + " " + a.get("preview", "")).lower()
            if any(kw in texto for kw in clima_keywords):
                if a not in result:
                    if len(result) >= cupo_total:
                        result.pop()
                    result.append(a)
                break

    result.sort(key=lambda a: a.get("scraped_at", ""), reverse=True)
    return result[:cupo_total]

