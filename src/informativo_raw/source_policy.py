"""Source tiers, editorial limits, and adaptive confidence policy."""

import json
import os
import sqlite3

from informativo_raw.config import DB_PATH, RUNTIME_DIR

def get_credibility_threshold(source_key: str) -> float:
    """Devuelve el umbral de credibilidad (0-1) para una fuente.
    
    Un artículo DEBE tener credibility score >= este umbral para publicarse.
    El score se normaliza de escala 1-10 a 0-1 dividiendo por 10.
    """
    from informativo_raw.config import CREDIBILITY_THRESHOLD
    s = source_key.upper()
    if s in TIER_CABLES:
        return CREDIBILITY_THRESHOLD.get("cables", 0.2)
    if s in TIER_FACTCHECK:
        return CREDIBILITY_THRESHOLD.get("factcheck", 0.2)
    if s in TIER_MAINSTREAM:
        return CREDIBILITY_THRESHOLD.get("mainstream", 0.4)
    if s in TIER_COMUNITARIAS:
        return CREDIBILITY_THRESHOLD.get("comunitarias", 0.3)
    if s in TIER_ZO:
        return CREDIBILITY_THRESHOLD.get("zonawest", 0.3)
    if s in TIER_INFOBAE:
        return CREDIBILITY_THRESHOLD.get("infobae", 0.5)
    if s in TIER_SECUNDARIAS:
        return CREDIBILITY_THRESHOLD.get("secundarias", 0.6)
    return CREDIBILITY_THRESHOLD.get("default", 0.5)

# ── Tier de fuentes ──────────────────────────────────────────────────

# Cables en español (prioridad máxima)
TIER_CABLES_ES = {
    "NA", "AP", "EFE", "PRENSALATINA",
    "BBCMUNDO", "FRANCE24",
    # Agenda política institucional (Julio 2026)
    "DIPUTADOS_NOV", "DIPUTADOS_DIP", "CASAROSADA", "SENADO",
}
# Cables en inglés (relleno, después de mainstream)
TIER_CABLES_EN = {
    "DW", "ALJAZEERA", "XINHUA", "TASS",
    "GUARDIAN", "KYODO", "ANSA", "DIPLOMAT", "MIDDLEEASTEYE",
    "IPS_EN", "IPS_NOTICIAS", "PROGRESSIVEINTL",
}
TIER_CABLES = TIER_CABLES_ES | TIER_CABLES_EN
TIER_COMUNITARIAS = {
    "ANRED", "INFONEWS", "LAVACA", "ANSOL",
    "ELRESALTADOR", "ELMEGAFONO", "TIERRAVIVA",
    "FMENTRANSITO", "TIEMPOAR",
    # Fase 1 (Junio 2026)
    "MUNDOGREMIAL", "INFOGREMIALES", "LATFEM",
    # Julio 2026 — Medios alternativos latinoamericanos
    "RESUMENLAT", "REBELION",
    # Diciembre 2026 — Cooperativas, comunitarias y sindicales (RSS verificados)
    "FARCO", "CANALABIERTO", "LATINTA",
    "ELGRITODELSUR", "ENFANTTERRIBLE", "RADIOGRAFICA",
}
TIER_ZO = {
    "UNMEDIO", "VIVIELOESTE", "ANTICIPOS", "ZOESTE", "OESTENOTI",
    "PRIMPLANO", "DIOESTE", "LACIUDAD", "ITUZAINGODIGITAL", "ANDIGITAL",
    "ZONANORTE",
    # Diciembre 2026 — Zona Oeste (RSS verificados)
    "ELCACTUS", "EL1DIGITAL", "NOFICCIONWEB",
}
TIER_MAINSTREAM = {
    "CLARIN", "PAGINA12", "LANACION", "AMBITO", "PERFIL",
    "ELDESTAPE", "ELDIARIOAR", "CRONICA",
    "BAENEGOCIOS", "C5N", "LETRAP",
    "EUROPAPRESS", "NODAL", "LAGACETA",
}
TIER_INFOBAE = {"INFOBAE"}
TIER_SECUNDARIAS = {"RT", "SPUTNIK"}
TIER_FACTCHECK = {"CHEQUEADO"}

# Se scrapean y archivan pero no entran al pasquín hasta decisión editorial.
FUENTES_SOLO_ARCHIVO = frozenset({
    "BLOOMBERG_ECONOMICS",
    "BLOOMBERG_MARKETS",
    "CGTN",
    "CONSORTIUMNEWS",
    "DEMOCRACYNOW",
    "GLOBALVOICES",
    "MINTPRESS",
    "PANAPRESS",
    "TELEPUBLICA_SUR",
    "THEGRAYZONE",
    "UPI",
    "YONHAP",
})

# ── Grupos económicos (penalización por conglomerado) ──────────────────
# Dos fuentes del mismo grupo cuentan como 1 para el límite por fuente.
# Si no están listadas, se tratan como grupo independiente (default).
ECONOMIC_GROUPS: dict[str, str] = {
    "CLARIN": "grupo_clarin",
    "C5N": "grupo_indalo",
    "PERFIL": "grupo_perfil",
}
def grupo_economico(source: str) -> str:
    """Devuelve el grupo económico de una fuente.
    Si no está en ECONOMIC_GROUPS, la fuente es su propio grupo."""
    return ECONOMIC_GROUPS.get(source.upper(), source.upper())


def max_por_grupo(source: str) -> int:
    """Máximo de artículos por grupo económico.

    Por tier: CABLES=3, COMUNITARIAS=3, ZO=2, MAINSTREAM=2, INFOBAE=1.
    """
    return max_por_fuente(source)

# Fuentes no argentinas (wire services internacionales, excluye NA)
NON_ARGENTINE_SOURCES = (TIER_CABLES - {"NA"}) | TIER_SECUNDARIAS

# ── Subconjuntos editoriales derivados (SSOT) ────────────────────────

SUR_GLOBAL_SOURCES = frozenset({
    "IPS_NOTICIAS", "IPS_EN", "PROGRESSIVEINTL", "PRENSALATINA",
    "NODAL", "RESUMENLAT", "REBELION",
})
COMUNITARIAS_AR = frozenset(TIER_COMUNITARIAS - SUR_GLOBAL_SOURCES)
ZO_OTHER = frozenset({"ANDIGITAL", "ZONANORTE"})
ZO_STRICT = frozenset(TIER_ZO - ZO_OTHER)
# INFOBAE entra en contraste editorial, pero no suma base_fuente en ranking comunitario.
MAINSTREAM_CONTRASTE = frozenset((TIER_MAINSTREAM - SUR_GLOBAL_SOURCES) | TIER_INFOBAE)
CABLES_REF_ES = frozenset(TIER_CABLES_ES - SUR_GLOBAL_SOURCES)
CABLES_REF_EN = frozenset(TIER_CABLES_EN - SUR_GLOBAL_SOURCES)

TIER_ORDER = [
    (TIER_CABLES, "cables"),
    (TIER_FACTCHECK, "factcheck"),
    (TIER_COMUNITARIAS | TIER_ZO, "comunitarias"),
    (TIER_MAINSTREAM, "mainstream"),
    (TIER_INFOBAE, "infobae"),
    (TIER_SECUNDARIAS, "secundarias"),
]


def tier_de_fuente(source: str) -> int:
    s = source.upper()
    if s in TIER_CABLES:
        return 1
    if s in TIER_FACTCHECK:
        return 2
    if s in TIER_COMUNITARIAS | TIER_ZO:
        return 3
    if s in TIER_MAINSTREAM:
        return 4
    if s in TIER_INFOBAE:
        return 5
    if s in TIER_SECUNDARIAS:
        return 6
    return 9


def max_por_fuente(source: str) -> int:
    """Máximo de artículos por fuente individual.
    
    Por tier: CABLES=3, COMUNITARIAS=3, ZO=2, MAINSTREAM=2, INFOBAE=1.
    """
    s = source.upper()
    if s in TIER_CABLES:
        return 3
    if s in TIER_COMUNITARIAS:
        return 3
    if s in TIER_ZO:
        return 2
    if s in TIER_MAINSTREAM:
        return 2
    if s in TIER_INFOBAE:
        return 1
    return 2


def get_scrape_frequency(source: str) -> int:
    """Devuelve cada cuántos ciclos se debe scrapear esta fuente.
    
    Returns:
        int: 1 = cada ciclo, 2 = cada 2 ciclos, etc.
    """
    from informativo_raw.config import TIER_SCRAPE_FREQUENCY
    s = source.upper()
    if s in TIER_CABLES:
        return TIER_SCRAPE_FREQUENCY.get("cables", 1)
    if s in TIER_FACTCHECK:
        return TIER_SCRAPE_FREQUENCY.get("factcheck", 1)
    if s in TIER_MAINSTREAM:
        return TIER_SCRAPE_FREQUENCY.get("mainstream", 1)
    if s in TIER_COMUNITARIAS:
        return TIER_SCRAPE_FREQUENCY.get("comunitarias", 2)
    if s in TIER_ZO:
        return TIER_SCRAPE_FREQUENCY.get("zonawest", 3)
    if s in TIER_SECUNDARIAS:
        return TIER_SCRAPE_FREQUENCY.get("secundarias", 4)
    if s in TIER_INFOBAE:
        return TIER_SCRAPE_FREQUENCY.get("infobae", 1)
    return TIER_SCRAPE_FREQUENCY.get("default", 2)


# ══════════════════════════════════════════════════════════════════════════
# Índice de confianza por fuente (auto-aprendido)
# ══════════════════════════════════════════════════════════════════════════

SOURCE_CONFIDENCE = {
    "AP": 10, "EFE": 10, "NA": 10,
    "PRENSALATINA": 8,
    "BBCMUNDO": 9, "FRANCE24": 8, "DW": 8,
    "ALJAZEERA": 7, "XINHUA": 5, "TASS": 5,
    "GUARDIAN": 9, "KYODO": 7, "ANSA": 8, "DIPLOMAT": 7, "MIDDLEEASTEYE": 6,
    "LANACION": 7, "CLARIN": 7, "AMBITO": 7, "PERFIL": 7,
    "ELDIARIOAR": 6, "ELDESTAPE": 6, "LETRAP": 6,
    "BAENEGOCIOS": 5, "PAGINA12": 5, "C5N": 5, "CRONICA": 5,
    "INFOBAE": 4,
    "LAGACETA": 6,
    "ANRED": 7, "LAVACA": 7, "ANSOL": 7, "INFONEWS": 7, "TIEMPOAR": 7,
    "FARCO": 7, "CANALABIERTO": 7, "LATINTA": 7, "RADIOGRAFICA": 7,
    "ELGRITODELSUR": 6, "ENFANTTERRIBLE": 6,
    "FMENTRANSITO": 5, "UNMEDIO": 5, "LACIUDAD": 5, "DIOESTE": 4,
    "ELCACTUS": 6, "EL1DIGITAL": 6, "NOFICCIONWEB": 6,
    "TIERRAVIVA": 4, "ELRESALTADOR": 4, "ELMEGAFONO": 3,
    "ZONANORTE": 2, "ANDIGITAL": 2, "VIVIELOESTE": 2,
    "ANTICIPOS": 2, "ZOESTE": 2, "OESTENOTI": 2, "PRIMPLANO": 2,
    "ITUZAINGODIGITAL": 2,
    "IPS_EN": 9, "IPS_NOTICIAS": 9,
    "INFOGREMIALES": 6, "LATFEM": 6, "MUNDOGREMIAL": 6,
    "PROGRESSIVEINTL": 6,
    "EUROPAPRESS": 5, "NODAL": 5,
    "RT": 3, "SPUTNIK": 2,
    "CHEQUEADO": 10,
}

CONFIDENCE_CACHE_PATH = os.path.join(
    str(RUNTIME_DIR),
    "confidence_cache.json",
)


def _load_confidence_cache() -> dict:
    try:
        with open(CONFIDENCE_CACHE_PATH, "r") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def _save_confidence_cache(cache: dict):
    try:
        with open(CONFIDENCE_CACHE_PATH, "w") as f:
            json.dump(cache, f, indent=2, ensure_ascii=False)
    except Exception:
        pass


def update_source_confidence(source_key: str, was_discarded: bool):
    s = source_key.upper()
    cache = _load_confidence_cache()
    entry = cache.setdefault(s, {"ajuste": 0, "total": 0, "discard": 0, "feedback": 0})
    entry["total"] += 1
    if was_discarded:
        entry["discard"] += 1
        ratio = entry["discard"] / max(entry["total"], 1)
        if ratio >= 0.6 and entry["total"] >= 5:
            entry["ajuste"] = max(entry.get("ajuste", 0) - 1, -5)
    elif entry["total"] >= 5:
        entry["ajuste"] = min(entry.get("ajuste", 0) + 0.5, 5)

    _save_confidence_cache(cache)


def penalizar_por_feedback(url: str | None = None, source_key: str | None = None):
    """Penaliza credibility basado en feedback de usuarios.
    
    Si un artículo fue reportado como basura, baja el score de su fuente.
    Si una fuente acumula muchos reportes en 24h, baja su score temporalmente.
    """
    cache = _load_confidence_cache()
    
    conn = None
    try:
        conn = sqlite3.connect(DB_PATH)
        if source_key:
            # Penalizar fuente completa por reportes recientes
            cur = conn.execute("""
                SELECT COUNT(*) FROM feedback f
                JOIN articles a ON f.url = a.url
                WHERE UPPER(a.source) = ?
                  AND f.created_at >= datetime('now', '-24 hours')
            """, (source_key.upper(),))
            count = cur.fetchone()[0]
            if count >= 3:
                entry = cache.setdefault(source_key.upper(), {"ajuste": 0, "total": 0, "discard": 0, "feedback": 0})
                entry["feedback"] = entry.get("feedback", 0) + 1
                entry["ajuste"] = max(entry.get("ajuste", 0) - 1, -5)
        elif url:
            # Penalizar la fuente de esa URL específica
            cur = conn.execute("SELECT source FROM articles WHERE url = ?", (url,))
            row = cur.fetchone()
            if row:
                penalizar_por_feedback(source_key=row[0])
    except Exception:
        pass
    finally:
        if conn is not None:
            conn.close()
    
    _save_confidence_cache(cache)


def get_source_confidence(source_key: str) -> int:
    s = source_key.upper()
    base = SOURCE_CONFIDENCE.get(s, 5)
    cache = _load_confidence_cache()
    ajuste = cache.get(s, {}).get("ajuste", 0)
    return int(max(1, min(10, base + ajuste)))

