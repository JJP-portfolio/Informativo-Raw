"""
formatear_utils.py — Utilidades compartidas entre formateadores de salida.

Funciones puras extraídas de formatear_pasquin.py y formatear_whatsapp.py
para eliminar duplicación (~20 líneas ahorradas por formateador).
"""

import html as _html
import re as _re
from datetime import datetime

# ── Constantes compartidas ────────────────────────────────────────────────

CIERRE_PATH = __import__("os").path.join(
    __import__("os").path.dirname(__import__("os").path.abspath(__file__)),
    "cierre.txt",
)

SECTION_EMOJIS = {
    "NACIONALES": "\U0001f1e6\U0001f1f7",
    "PROVINCIAL_AMBA": "\U0001f3db\ufe0f",
    "PROVINCIAL": "\U0001f3db\ufe0f",
    "INTERNACIONALES": "\U0001f310",
    "ZONA OESTE": "\U0001f4cd",
    "DEPORTES": "\u26bd",
    "VERIFICACION": "\U0001f50d",
    "CLIMA": "\U0001f324\ufe0f",
    "GENERAL": "\U0001f4f0",
}

SECTION_ORDER = [
    "NACIONALES", "PROVINCIAL_AMBA", "PROVINCIAL", "INTERNACIONALES",
    "ZONA OESTE", "DEPORTES", "VERIFICACION",
    "GENERAL",
]

INTERNAL_SECTIONS = [
    "NACIONALES", "PROVINCIAL_AMBA", "PROVINCIAL", "INTERNACIONALES",
    "ZONA OESTE", "DEPORTES", "VERIFICACION",
    "GENERAL",
]

# ── Marcadores ────────────────────────────────────────────────────────────


def _markers(a: dict) -> str:
    m = []
    if a.get("_propaganda"):
        m.append("\u26a0\ufe0f")
    if a.get("_desmentido"):
        m.append("\u274c")
    elif a.get("_chequeado_ref"):
        m.append("\u2705")
    return " " + " ".join(m) if m else ""


# ── Texto ─────────────────────────────────────────────────────────────────


def _truncar(texto: str, max_len: int) -> str:
    if len(texto) <= max_len:
        return texto
    return texto[: max_len - 3].rsplit(" ", 1)[0] + "..."


# ── Fechas ────────────────────────────────────────────────────────────────


def _dia_semana(dt: datetime) -> str:
    dias = ["lunes", "martes", "mi\u00e9rcoles", "jueves", "viernes", "s\u00e1bado", "domingo"]
    return dias[dt.weekday()]


def _format_fecha(dt: datetime) -> str:
    meses = ["", "enero", "febrero", "marzo", "abril", "mayo", "junio",
             "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
    return f"{_dia_semana(dt)} {dt.day}/{dt.month}/{dt.year}"


# ── Palabras clave para deportes argentinos ───────────────────────────────

_KEYWORDS_DEPORTES_ARG = [
    "argentina", "argentin", "selección", "seleccion",
    "scaloneta", "albiceleste", "colapinto",
    "boca", "river", "racing", "independiente",
    # Deportes globales (issue #2: evitar que se eliminen noticias deportivas mundiales)
    "mundial", "fifa", "uefa", "world cup", "balogun",
    "olimpíada", "olimpiada", "jjoo", "juegos olímpicos",
    "champions", "libertadores", "sudamericana",
    "recopa", "supercopa", "europa league",
    "tenis", "wimbledon", "roland garros", "us open", "australian open",
    "fórmula 1", "f1", "motogp", "nba", "nfl", "mlb",
]


def tiene_deportes_arg(articulos: list[dict]) -> bool:
    """
    Determina si la sección DEPORTES contiene al menos un artículo
    sobre deporte argentino (selección nacional, clubes argentinos,
    atletas argentinos destacados).
    """
    for a in articulos:
        t = (a.get("title") or "").lower()
        p = (a.get("preview") or "").lower()
        haystack = t + " " + p
        if any(k in haystack for k in _KEYWORDS_DEPORTES_ARG):
            return True
    return False


def _limpiar_preview(text: str) -> str:
    if not text:
        return ""
    text = _html.unescape(text)
    text = _re.sub(
        r'(?i)The post .+? first appeared on [^.\n]+\.?\s*$',
        '', text
    ).strip()
    text = _re.sub(r'<[^>]+>', '', text)
    text = _re.sub(r'^\s*[^,\n]+,\s*\d{1,2}\s+\w+\s+\(\w+\)\s*[–\-]\s*', '', text)
    text = _re.sub(r'^\s*\([^)]*\)\s*[–\-]\s*', '', text)
    return text.strip()


def claves_seccion(
    sections: dict,
    aliases: dict[str, str] | None = None,
) -> dict[str, str]:
    """Map internal section names to the keys present in a payload."""
    aliases = aliases or {}
    registry: dict[str, str] = {}
    for section_key in sections:
        normalized = section_key.upper().replace(" / ", "_").replace(" ", "_").replace("/", "_")
        registry[normalized] = section_key
        if section_key in aliases:
            registry[aliases[section_key]] = section_key

    return {
        internal: (
            internal
            if internal in sections
            else registry.get(internal, internal)
        )
        for internal in INTERNAL_SECTIONS
    }


def generar_cadena(data: dict, aliases: dict[str, str] | None = None) -> str:
    """Build the short headline chain used by Telegram and WhatsApp."""
    custom = data.get("_cadena")
    if custom and isinstance(custom, str) and custom.strip():
        return custom.strip()[:800]

    parts = []
    sections = data.get("sections", {})
    keys = claves_seccion(sections, aliases)
    for section in ["NACIONALES", "INTERNACIONALES", "PROVINCIAL_AMBA", "PROVINCIAL"]:
        articles = sections.get(keys.get(section, section), [])
        for article in articles[:1]:
            title = (article.get("title") or "").strip().strip("\"'")
            if title:
                parts.append(_truncar(title, 80))
            break
    if not parts:
        return ""
    return ", ".join(parts[:3])[:297]


def extraer_fuentes(data: dict) -> list[str]:
    """Extract unique, alphabetically sorted source names."""
    sources: set[str] = set()
    for articles in data.get("sections", {}).values():
        for article in articles:
            for source in article.get("source", "").upper().split(", "):
                source = source.strip()
                if source:
                    sources.add(source)
    return sorted(sources)
