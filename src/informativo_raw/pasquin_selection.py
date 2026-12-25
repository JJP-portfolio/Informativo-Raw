"""Article pool selection and diversification for pasquin generation."""

from __future__ import annotations

import hashlib
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from typing import Callable

from informativo_raw.config import DB_PATH
from informativo_raw.filter_engine import (
    SQL_URL_EXCLUDE,
    _extraer_terminos_clave,
    detectar_blindspots,
    score_noticiabilidad_comunitaria,
)
from informativo_raw.domain.text import (
    limpiar_preview as _limpiar_preview,
    truncar_preview as _truncar_preview,
)
from informativo_raw.source_policy import (
    CABLES_REF_EN,
    CABLES_REF_ES,
    COMUNITARIAS_AR,
    MAINSTREAM_CONTRASTE,
    SUR_GLOBAL_SOURCES,
    TIER_COMUNITARIAS,
    TIER_FACTCHECK,
    TIER_SECUNDARIAS,
    TIER_ZO,
    ZO_OTHER,
    ZO_STRICT,
    grupo_economico,
    max_por_grupo,
    tier_de_fuente,
)

FUENTES_LOCALES = TIER_ZO | TIER_COMUNITARIAS

WINDOW_HOURS_PROCESOS = 96
WINDOW_HOURS_COYUNTURA = 48


def _es_hoy(ref_date: str | None) -> bool:
    if not ref_date:
        return True
    ahora_local = datetime.now().strftime("%Y-%m-%d")
    ahora_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return ref_date in (ahora_local, ahora_utc)


def _calcular_anchor_dt(ref_date: str | None) -> datetime:
    """Devuelve la marca temporal de referencia alineada con CURRENT_TIMESTAMP (UTC) y reloj local."""
    ahora_local = datetime.now()
    ahora_utc = datetime.now(timezone.utc).replace(tzinfo=None)
    ahora = max(ahora_local, ahora_utc)
    if _es_hoy(ref_date):
        return ahora
    try:
        return datetime.strptime(f"{ref_date} 23:59:59", "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return ahora


def _parse_scraped_dt(raw: str | None) -> datetime | None:
    """Parsea timestamps ISO o SQLite ('YYYY-MM-DD HH:MM:SS') a datetime naive."""
    if not raw:
        return None
    texto = str(raw).strip().replace("Z", "")
    if "+" in texto[10:]:
        texto = texto.split("+", 1)[0]
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S.%f"):
        try:
            return datetime.strptime(texto, fmt)
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(texto).replace(tzinfo=None)
    except ValueError:
        return None


def _frescura_suave(articulo: dict, anchor_dt: datetime, max_bonus: float = 4.0) -> float:
    """Aporta un bonus lineal acotado (+0..+4) dentro de una ventana de 96 horas."""
    dt = _parse_scraped_dt(articulo.get("scraped_at"))
    if dt is None:
        return 0.0
    edad_horas = (anchor_dt - dt).total_seconds() / 3600.0
    if edad_horas <= 0:
        return max_bonus
    if edad_horas >= WINDOW_HOURS_PROCESOS:
        return 0.0
    return max_bonus * (1.0 - edad_horas / float(WINDOW_HOURS_PROCESOS))


def _fetch_pool_for_sources(
    sources: set[str] | frozenset[str],
    *,
    hours: int,
    per_source_limit: int,
    ref_date: str | None = None,
    exclude_ids: set[int] | None = None,
    db_path: str | None = None,
) -> list[dict]:
    """Obtiene hasta `per_source_limit` artículos recientes por fuente sin crowd-out."""
    if not sources or per_source_limit <= 0 or hours <= 0:
        return []

    anchor_str = _calcular_anchor_dt(ref_date).strftime("%Y-%m-%d %H:%M:%S")
    sources_upper = sorted({str(s).upper() for s in sources if s})
    if not sources_upper:
        return []

    placeholders = ",".join("?" for _ in sources_upper)
    upper_clause = ""
    params: list[object] = [anchor_str, f"-{int(hours)} hours"]
    if not _es_hoy(ref_date):
        upper_clause = "AND datetime(scraped_at) <= datetime(?)"
        params.append(anchor_str)
    params.extend(sources_upper)

    exclude_clause = ""
    if exclude_ids:
        excl_sorted = sorted(int(i) for i in exclude_ids)
        excl_placeholders = ",".join("?" for _ in excl_sorted)
        exclude_clause = f"AND id NOT IN ({excl_placeholders})"
        params.extend(excl_sorted)

    params.append(int(per_source_limit))

    query = f"""
        WITH ranked AS (
            SELECT *,
                   ROW_NUMBER() OVER (
                       PARTITION BY UPPER(source)
                       ORDER BY datetime(scraped_at) DESC, id DESC
                   ) AS _rn
            FROM articles
            WHERE {SQL_URL_EXCLUDE}
              AND datetime(scraped_at) >= datetime(?, ?)
              {upper_clause}
              AND UPPER(source) IN ({placeholders})
              {exclude_clause}
        )
        SELECT * FROM ranked
        WHERE _rn <= ?
        ORDER BY datetime(scraped_at) DESC, id DESC
    """
    with closing(sqlite3.connect(db_path or DB_PATH)) as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.execute(query, params)
        rows = []
        for row in cur.fetchall():
            item = dict(row)
            item.pop("_rn", None)
            rows.append(item)
        return rows


def _primary_source(articulo: dict) -> str:
    return (articulo.get("source") or "?").split(",")[0].strip().upper() or "?"


def _seleccion_diversa(
    articles: list[dict],
    cupo: int,
    *,
    score_fn: Callable[[dict], float] | None = None,
    usar_tier_como_prioridad: bool = True,
    ref_date: str | None = None,
    penalizacion_fuente: float = 0.0,
    penalizacion_tema: float = 0.0,
) -> list[dict]:
    """Selecciona artículos diversificando por grupo económico y opcionalmente MMR editorial.

    Cuando `score_fn` es None mantiene el modo legacy exacto (tier + preview length +
    round-robin por grupo económico). Cuando se provee `score_fn`, aplica selección
    greedy tipo MMR ligero con frescura acotada, penalización por repetición de grupo
    y solapamiento temático (Jaccard de términos), con desempate diario determinista.
    """
    if cupo <= 0 or not articles:
        return []

    if score_fn is None:
        # ── Modo legacy ──
        por_grupo: dict[str, list[dict]] = {}
        for a in articles:
            grp = grupo_economico(a.get("source", "?"))
            por_grupo.setdefault(grp, []).append(a)

        for grp in por_grupo:
            por_grupo[grp].sort(key=lambda x: len(x.get("preview", "") or ""), reverse=True)

        def _mejor_tier(grp: str) -> int:
            srcs = {a.get("source", "?") for a in por_grupo[grp]}
            return min(tier_de_fuente(s) for s in srcs) if srcs else 9

        orden = sorted(por_grupo.keys(), key=lambda g: (_mejor_tier(g), g))

        llevo: dict[str, int] = {}
        resultado: list[dict] = []

        while len(resultado) < cupo:
            hubo_avance = False
            for grp in orden:
                if len(resultado) >= cupo:
                    break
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

    # ── Modo editorial MMR ligero ──
    anchor_dt = _calcular_anchor_dt(ref_date)
    ref_salt = ref_date or ""
    pendientes = list(articles)
    base_scores = [float(score_fn(a)) + _frescura_suave(a, anchor_dt) for a in pendientes]
    term_sets = [set(_extraer_terminos_clave(a.get("title") or "")) for a in pendientes]
    grp_hashes = [
        hashlib.sha256(
            f"{ref_salt}:{grupo_economico(_primary_source(a))}".encode("utf-8")
        ).hexdigest()
        for a in pendientes
    ]

    llevo = {}
    resultado = []
    resultado_terms: list[set[str]] = []
    chosen_indices: set[int] = set()

    while len(resultado) < cupo:
        best_idx: int | None = None
        best_key: tuple[float, int, str] | None = None

        for i, cand in enumerate(pendientes):
            if i in chosen_indices:
                continue
            src = _primary_source(cand)
            grp = grupo_economico(src)
            ya_llevo = llevo.get(grp, 0)
            if ya_llevo >= max_por_grupo(src):
                continue

            max_j = 0.0
            if resultado_terms and penalizacion_tema > 0 and term_sets[i]:
                cand_terms = term_sets[i]
                for r_terms in resultado_terms:
                    if not r_terms:
                        continue
                    union_len = len(cand_terms | r_terms)
                    if union_len:
                        jaccard = len(cand_terms & r_terms) / union_len
                        if jaccard > max_j:
                            max_j = jaccard

            mmr_score = (
                base_scores[i]
                - penalizacion_fuente * ya_llevo
                - penalizacion_tema * max_j
            )
            tier_key = -tier_de_fuente(src) if usar_tier_como_prioridad else 0
            rank_key = (round(mmr_score, 6), tier_key, grp_hashes[i])
            if best_key is None or rank_key > best_key:
                best_key = rank_key
                best_idx = i

        if best_idx is None:
            break

        chosen_indices.add(best_idx)
        chosen = pendientes[best_idx]
        grp_chosen = grupo_economico(_primary_source(chosen))
        llevo[grp_chosen] = llevo.get(grp_chosen, 0) + 1
        resultado.append(chosen)
        resultado_terms.append(term_sets[best_idx])

    return resultado


def _normalizar_titulo_clave(titulo: str) -> str:
    return " ".join((titulo or "").lower().split())


def fetch_latest_articles(
    limit: int,
    exclude_ids: set[int] | None = None,
    ref_date: str | None = None,
    alt_first: bool = False,
    *,
    article_validator,
    allow_enrichment_candidates: bool = False,
    perfil: str = "comunitario",
    days: int | None = None,
) -> list[dict]:
    """Obtiene y selecciona los artículos según el perfil editorial y diversidad de fuentes.

    Args:
        limit: Cantidad máxima de artículos a devolver.
        exclude_ids: IDs a excluir antes de aplicar el límite por fuente.
        ref_date: Fecha de referencia en formato YYYY-MM-DD (default: hoy).
        alt_first: Alias compatible; si es True fuerza perfil='comunitario'.
        article_validator: Predicado editorial para validar candidatos.
        allow_enrichment_candidates: Permite pasar candidatos cuyo único problema es copete corto.
        perfil: Perfil de selección ('comunitario', 'equilibrado', 'cables').
        days: Si > 0, sobreescribe ambas ventanas (procesos y coyuntura) a days * 24 horas.
    """
    if limit <= 0:
        return []

    exclude_set = set(exclude_ids or set())
    ref_date = ref_date or datetime.now().strftime("%Y-%m-%d")
    perfil_efectivo = "comunitario" if alt_first else (perfil or "comunitario")

    if days is not None and days > 0:
        hours_procesos = int(days) * 24
        hours_coyuntura = int(days) * 24
    else:
        hours_procesos = WINDOW_HOURS_PROCESOS
        hours_coyuntura = WINDOW_HOURS_COYUNTURA

    # ROW_NUMBER por fuente para evitar crowd-out de medios de alto volumen
    comunitarias_ar_raw = _fetch_pool_for_sources(
        COMUNITARIAS_AR,
        hours=hours_procesos,
        per_source_limit=max(4, min(8, limit)),
        ref_date=ref_date,
        exclude_ids=exclude_set,
    )
    sur_global_raw = _fetch_pool_for_sources(
        SUR_GLOBAL_SOURCES,
        hours=hours_procesos,
        per_source_limit=max(4, min(8, limit)),
        ref_date=ref_date,
        exclude_ids=exclude_set,
    )
    zo_strict_raw = _fetch_pool_for_sources(
        ZO_STRICT,
        hours=hours_procesos,
        per_source_limit=max(4, min(8, limit)),
        ref_date=ref_date,
        exclude_ids=exclude_set,
    )
    zo_other_raw = _fetch_pool_for_sources(
        ZO_OTHER,
        hours=hours_coyuntura,
        per_source_limit=4,
        ref_date=ref_date,
        exclude_ids=exclude_set,
    )
    factchecks_raw = _fetch_pool_for_sources(
        TIER_FACTCHECK,
        hours=hours_procesos,
        per_source_limit=4,
        ref_date=ref_date,
        exclude_ids=exclude_set,
    )
    cables_es_raw = _fetch_pool_for_sources(
        CABLES_REF_ES,
        hours=hours_coyuntura,
        per_source_limit=max(4, min(6, limit)),
        ref_date=ref_date,
        exclude_ids=exclude_set,
    )
    cables_en_raw = _fetch_pool_for_sources(
        CABLES_REF_EN,
        hours=hours_coyuntura,
        per_source_limit=max(3, min(5, limit)),
        ref_date=ref_date,
        exclude_ids=exclude_set,
    )
    mainstream_raw = _fetch_pool_for_sources(
        MAINSTREAM_CONTRASTE,
        hours=hours_coyuntura,
        per_source_limit=max(4, min(6, limit)),
        ref_date=ref_date,
        exclude_ids=exclude_set,
    )
    secundarias_raw = _fetch_pool_for_sources(
        TIER_SECUNDARIAS,
        hours=hours_coyuntura,
        per_source_limit=3,
        ref_date=ref_date,
        exclude_ids=exclude_set,
    )

    def validar_lista(arts: list[dict], check_fem: bool = False) -> list[dict]:
        validos = []
        for article in arts:
            if article_validator(article, check_femicidio=check_fem):
                validos.append(article)
                continue

            # La validación estricta se repite después del enriquecimiento.
            # Aquí solo dejamos pasar candidatos cuyo único problema probable
            # sea un copete ausente, corto o truncado sin oración completa.
            if not allow_enrichment_candidates:
                continue
            preview_clean = _limpiar_preview(article.get("preview") or "")
            if (
                preview_clean
                and len(preview_clean) >= 100
                and _truncar_preview(preview_clean, 1100)
            ):
                continue
            probe = dict(article)
            probe["preview"] = "Contenido pendiente de enriquecimiento."
            if article_validator(probe, check_femicidio=check_fem):
                validos.append(article)
        return validos

    comunitarias_ar_v = validar_lista(comunitarias_ar_raw)
    sur_global_v = validar_lista(sur_global_raw)
    zo_strict_v = validar_lista(zo_strict_raw)
    zo_other_v = validar_lista(zo_other_raw)
    factchecks_v = validar_lista(factchecks_raw)
    cables_es_v = validar_lista(cables_es_raw)
    cables_en_v = validar_lista(cables_en_raw)
    mainstream_v = validar_lista(mainstream_raw)
    secundarias_v = validar_lista(secundarias_raw)

    # Blindspots una sola vez sobre comunitarias_ar + sur_global
    try:
        bs_list = detectar_blindspots(comunitarias_ar_v + sur_global_v, horas=hours_procesos)
    except Exception:
        bs_list = []
    blindspot_ids = {int(b["id"]) for b in bs_list if b.get("id") is not None}
    blindspot_titles = {
        _normalizar_titulo_clave(b.get("titulo", ""))
        for b in bs_list
        if b.get("titulo")
    }

    def _anotar(arts: list[dict], bucket: str) -> list[dict]:
        for a in arts:
            bd = score_noticiabilidad_comunitaria(
                a,
                blindspot_ids=blindspot_ids,
                blindspot_titles=blindspot_titles,
                return_breakdown=True,
            )
            a["_score_editorial"] = bd["score"]
            a["_score_breakdown"] = bd
            a["_blindspot"] = bool(bd["is_blindspot"])
            a["_bucket"] = bucket
        return arts

    comunitarias_ar_v = _anotar(comunitarias_ar_v, "comunitarias_ar")
    sur_global_v = _anotar(sur_global_v, "sur_global")
    zo_strict_v = _anotar(zo_strict_v, "zo_strict")
    zo_other_v = _anotar(zo_other_v, "zo_other")
    factchecks_v = _anotar(factchecks_v, "factcheck")
    cables_es_v = _anotar(cables_es_v, "cables_es")
    cables_en_v = _anotar(cables_en_v, "cables_en")
    mainstream_v = _anotar(mainstream_v, "mainstream")
    secundarias_v = _anotar(secundarias_v, "secundarias")

    result: list[dict] = []
    seen_ids: set[int] = set()
    cupo_total = limit

    def _agregar(pool: list[dict], cupo: int) -> int:
        faltan = cupo_total - len(result)
        if cupo <= 0 or faltan <= 0 or not pool:
            return 0
        disponibles = [a for a in pool if a.get("id") not in seen_ids]
        if not disponibles:
            return 0
        elegidos = _seleccion_diversa(
            disponibles,
            min(cupo, faltan),
            score_fn=lambda a: a.get("_score_editorial", 0.0),
            usar_tier_como_prioridad=False,
            ref_date=ref_date,
            penalizacion_fuente=14.0,
            penalizacion_tema=18.0,
        )
        for a in elegidos:
            if a.get("id") is not None:
                seen_ids.add(int(a["id"]))
            result.append(a)
        return len(elegidos)

    if perfil_efectivo == "equilibrado":
        _agregar(cables_es_v, min(3, max(1, round(limit * 0.15))))
        _agregar(zo_strict_v, min(3, max(1, round(limit * 0.15))))
        _agregar(comunitarias_ar_v, min(4, max(1, round(limit * 0.20))))
        _agregar(sur_global_v, min(3, max(1, round(limit * 0.15))))
        if len(result) < cupo_total:
            _agregar(zo_other_v, 1)
        if limit >= 8 and len(result) < cupo_total:
            _agregar(factchecks_v, 1)
        if len(result) < cupo_total:
            _agregar(mainstream_v, cupo_total - len(result))
        if len(result) < cupo_total:
            _agregar(cables_en_v, 2)
        if len(result) < cupo_total:
            _agregar(secundarias_v, 1)
        for pool_resto in (comunitarias_ar_v, sur_global_v, zo_strict_v, cables_es_v, mainstream_v):
            if len(result) >= cupo_total:
                break
            _agregar(pool_resto, cupo_total - len(result))

    elif perfil_efectivo == "cables":
        _agregar(cables_es_v, max(3, round(limit * 0.25)))
        _agregar(sur_global_v, max(1, round(limit * 0.15)))
        _agregar(cables_en_v, max(2, round(limit * 0.15)))
        if limit >= 8:
            _agregar(factchecks_v, 1)
        _agregar(comunitarias_ar_v, max(1, round(limit * 0.15)))
        _agregar(zo_strict_v, max(1, round(limit * 0.10)))
        if len(result) < cupo_total:
            _agregar(mainstream_v, cupo_total - len(result))
        for pool_resto in (cables_es_v, sur_global_v, cables_en_v, comunitarias_ar_v, zo_strict_v, secundarias_v, mainstream_v):
            if len(result) >= cupo_total:
                break
            _agregar(pool_resto, cupo_total - len(result))

    else:
        # ── Perfil por defecto: pirámide "comunitario" ──
        cupo_com = round(limit * 0.30)
        cupo_zo = round(limit * 0.20)
        cupo_sur = round(limit * 0.20)
        cupo_fc = 1 if limit >= 8 else 0
        cupo_cables_es = max(1, round(limit * 0.10))
        max_mainstream = min(4, max(1, round(limit * 0.20)))

        _agregar(comunitarias_ar_v, cupo_com)
        zo_agregados = _agregar(zo_strict_v, cupo_zo)
        if zo_agregados < cupo_zo:
            _agregar(zo_other_v, min(1, cupo_zo - zo_agregados))
        _agregar(sur_global_v, cupo_sur)
        if cupo_fc:
            _agregar(factchecks_v, cupo_fc)
        _agregar(cables_es_v, cupo_cables_es)

        mainstream_taken = 0
        restantes_inicial = cupo_total - len(result)
        if restantes_inicial > 0:
            cupo_main_inicial = min(max_mainstream, max(1, restantes_inicial))
            mainstream_taken += _agregar(mainstream_v, cupo_main_inicial)

        # Backfill ordenado hasta completar cupo_total
        if len(result) < cupo_total:
            _agregar(comunitarias_ar_v, cupo_total - len(result))
        if len(result) < cupo_total:
            _agregar(sur_global_v, cupo_total - len(result))
        if len(result) < cupo_total:
            _agregar(zo_strict_v, cupo_total - len(result))
        if len(result) < cupo_total:
            _agregar(cables_es_v, cupo_total - len(result))
        if len(result) < cupo_total and mainstream_taken < max_mainstream:
            mainstream_taken += _agregar(mainstream_v, max_mainstream - mainstream_taken)
        if len(result) < cupo_total:
            _agregar(cables_en_v, cupo_total - len(result))
        if len(result) < cupo_total:
            _agregar(secundarias_v, cupo_total - len(result))
        if len(result) < cupo_total:
            _agregar(mainstream_v, cupo_total - len(result))

    result.sort(
        key=lambda a: (a.get("_score_editorial", 0.0), a.get("scraped_at", "")),
        reverse=True,
    )
    return result[:cupo_total]
