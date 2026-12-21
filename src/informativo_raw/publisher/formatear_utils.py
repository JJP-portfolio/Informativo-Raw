"""Utilidades compartidas entre los formateadores de Telegram, WhatsApp y publicación."""

import html as _html
import re as _re
import unicodedata as _unicodedata
from datetime import datetime

# ── Constantes compartidas ────────────────────────────────────────────────

CANAL_LINK = "t.me/INFORMATIVORAW"
WHATSAPP_LINK = "https://chat.whatsapp.com/INFORMATIVORAW"
MP_ALIAS = "MP_ALIAS_PLACEHOLDER"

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


def _normalizar_texto(texto: str) -> str:
    """Normaliza Unicode y repara mojibake inequívoco de una sola pasada."""
    if not texto:
        return ""
    texto = _unicodedata.normalize("NFC", str(texto))
    if _re.search(r"(?:Ã.|Â.|â€|â€™|â€œ|â€¦)", texto):
        try:
            reparado = texto.encode("latin-1").decode("utf-8")
            if reparado.count("�") <= texto.count("�"):
                texto = reparado
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass
    return texto


def _normalizar_titulo(texto: str) -> str:
    texto = _normalizar_texto(texto).strip()
    texto = _re.sub(
        r'(?:(?<=[”"»])|\s+)\s*[Pp]or\s*[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+(?:\s+(?:y\s+)?[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+){1,4}\s*$',
        "",
        texto,
    )
    texto = _re.sub(r'([A-ZÁÉÍÓÚÑa-záéíóúñ])([“«])', r'\1: \2', texto)
    texto = _re.sub(r'([”»])([A-ZÁÉÍÓÚÑa-záéíóúñ])', r'\1 \2', texto)
    texto = _re.sub(r"\s+([,.;:!?])", r"\1", texto)
    texto = _re.sub(r"([.!?])(?=[A-ZÁÉÍÓÚÑ])", r"\1 ", texto)
    texto = _re.sub(
        r"\b(enero|febrero|marzo|abril|mayo|junio|julio|agosto|"
        r"septiembre|octubre|noviembre|diciembre)(?=(?:el|la|los|las)\b)",
        r"\1 ",
        texto,
        flags=_re.IGNORECASE,
    )
    return _re.sub(r"\s+", " ", texto).strip()


def _truncar(texto: str, max_len: int) -> str:
    texto = _normalizar_texto(texto)
    if len(texto) <= max_len:
        return texto
    corte = texto[: max_len - 3].rsplit(" ", 1)[0].rstrip()
    words = corte.split()
    while words and words[-1].strip(".,;:!?").lower() in _TRAILING_INCOMPLETE_WORDS:
        words.pop()
    return " ".join(words).rstrip(" .,;:…") + "..."


_TRAILING_INCOMPLETE_WORDS = {
    "a", "al", "ante", "bajo", "como", "con", "contra", "cual", "cuando",
    "de", "del", "desde", "donde", "durante", "el", "en", "entre", "esa",
    "esas", "ese", "esos", "esta", "estas", "este", "estos", "fue", "gran",
    "hacia", "hasta", "la", "las", "le", "les", "lo", "los", "mas", "más",
    "mayor", "menor", "mi", "mis", "muy", "ni", "no", "nuevo", "nueva",
    "o", "otra", "otro", "para", "pero", "por", "primer", "primera", "que",
    "quien", "se", "según", "ser", "si", "sin", "sobre", "su", "sus", "tan",
    " tras", "tras", "un", "una", "unas", "uno", "unos", "y", "ya",
}


def _truncar_preview(texto: str, max_len: int) -> str:
    """Conserva solo oraciones completas dentro del límite del copete."""
    texto = _normalizar_texto(texto).strip()
    was_truncated = texto.endswith(("...", "…"))
    if was_truncated:
        texto = texto.rstrip(".…").rstrip()
        if not texto:
            return ""

    if not was_truncated and len(texto) <= max_len and texto.endswith((".", "!", "?", "…")):
        return texto

    if len(texto) <= max_len and not was_truncated:
        sentence_end = max(
            texto.rfind("."),
            texto.rfind("!"),
            texto.rfind("?"),
            texto.rfind("…"),
        )
        return texto[:sentence_end + 1].rstrip() if sentence_end >= 0 else ""

    corte = texto[:max_len].rsplit(" ", 1)[0].rstrip()
    sentence_end = max(
        corte.rfind("."),
        corte.rfind("!"),
        corte.rfind("?"),
        corte.rfind("…"),
    )
    if sentence_end >= 0:
        return corte[:sentence_end + 1].rstrip()
    return ""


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
    "scaloneta", "albiceleste", "scaloni", "messi", "colapinto",
    "boca", "river", "racing", "independiente", "san lorenzo",
    "vélez", "velez", "huracán", "huracan", "lanús", "lanus",
    "estudiantes", "gimnasia", "rosario central", "newell",
    "talleres", "belgrano", "defensa y justicia", "platense",
    "banfield", "temperley", "chacarita", "sarmiento", "tigre",
    "argentinos juniors", "godoy cruz", "atletico tucuman", "atlético tucumán",
    "libertadores", "sudamericana", "recopa", "copa argentina",
    "liga profesional", "torneo apertura", "torneo clausura", "superclásico",
    "mundial", "mundial 2026", "pumas", "leonas",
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
    text = _normalizar_texto(_html.unescape(text))
    text = _re.sub(
        r'(?i)The post .+? first appeared on [^.\n]+\.?\s*$',
        '', text
    ).strip()
    text = _re.sub(
        r'(?i)\s*The post .+? appeared first on [^.\n]+\.?\s*$',
        '', text
    ).strip()
    text = _re.sub(
        r'(?is)\s*(?:\[\u2026\]|\[\.\.\.\])?\s*La entrada .+? se public[óo] primero en [^.\n]+\.?\s*$',
        '', text
    ).strip()
    text = _re.sub(
        r'(?is)\s*(?:\[\u2026\]|\[\.\.\.\])\s*La entrada [^\n]+$',
        '', text
    ).strip()
    text = _re.sub(
        r'(?im)^\s*La entrada .+? se public[óo] primero en [^\n]+$',
        '', text
    ).strip()
    text = _re.sub(r'<[^>]+>', '', text)
    text = _re.sub(r"\s+([,.;:!?])", r"\1", text)
    text = _re.sub(r'([!?])(?=[A-ZÁÉÍÓÚÑ])', r'\1 ', text)
    text = _re.sub(r"\s*(?:\[\u2026\]|\[\.\.\.\]|\u2026|\.\.\.)\s*$", "", text)
    text = _re.sub(r"\s*(?:\[\u2026\]|\[\.\.\.\])\s*", " ", text)
    # Datelines de agencia con o sin coma y con nombres multi-palabra entre paréntesis
    # Ej: "BRUSELAS 23 Nov. (EUROPA PRESS) -", "Lima 17 Oct. (ANDINA) -", "BUENOS AIRES, 23 nov (NA) —"
    text = _re.sub(
        r'^\s*[A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑa-záéíóúñ .,\'-]{1,40},?\s*\d{1,2}\s+(?:de\s+)?[A-Za-zÁÉÍÓÚÑáéíóúñ]+\.?\s*\([A-ZÁÉÍÓÚÑa-záéíóúñ0-9\s.]{2,25}\)\s*[–—\-]*\s*',
        '',
        text,
    )
    # Datelines simples ALL-CAPS al inicio (ej: "BRASILIA.– ", "WASHINGTON — ")
    text = _re.sub(
        r'^\s*[A-ZÁÉÍÓÚÑÜÃÕÇ][A-ZÁÉÍÓÚÑÜÃÕÇ\s.,\'-]{2,34}'
        r'(?:\s*\.\s*[–—\-]+|\s+[–—\-]+|[–—])\s+',
        '',
        text,
    )
    # Fechas sueltas al inicio de copetes WordPress/FARCO (ej: "16 diciembre, 2026 ")
    text = _re.sub(
        r'^\s*\d{1,2}\s+(?:de\s+)?(?:enero|febrero|marzo|abril|mayo|junio|'
        r'julio|agosto|septiembre|setiembre|octubre|noviembre|diciembre),?\s+\d{4}\s+',
        '',
        text,
        flags=_re.I,
    )
    text = _re.sub(r'^\s*\([^)]*\)\s*[–—\-]+\s*', '', text)
    text = _re.sub(
        r'\s+(?:Por|por)\s+[^,\n]{2,100},\s*para\s*$',
        '',
        text,
    )
    # Firmas de autor aisladas o con agencia/ciudad en 1 o 2 líneas
    # Ej: "Susana Lara - Agencia Tierra Viva\n —Rio Negro", "Nadia Luna—Antalya, Turquía"
    text = _re.sub(
        r'(?is)^\s*(?:Por\s+)?[A-ZÁÉÍÓÚÑ][\wÁÉÍÓÚÑáéíóúñ\'’-]+(?:\s+[A-ZÁÉÍÓÚÑ][\wÁÉÍÓÚÑáéíóúñ\'’-]+){1,3}'
        r'(?:\s*[-–—]\s*[^\n.!?]{2,50})?(?:\s*\n\s*[-–—]\s*[^\n.!?]{2,50})?\s*$',
        '',
        text,
    )
    text = _re.sub(
        r'(?is)^\s*Informe\s+(?:semanal|mensual|especial|t[ée]cnico)\s+de[^\n.!?]+[-–—]\s*$',
        '',
        text,
    )
    text = _re.sub(r'(?im)^\s*[—-]\s*Corresponsal[^\n]*$', '', text)
    text = _re.sub(r"[ \t]{2,}", " ", text)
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
    seen_sections = set()
    for section in ["NACIONALES", "INTERNACIONALES", "PROVINCIAL_AMBA", "PROVINCIAL", "ZONA OESTE"]:
        sec_key = keys.get(section, section)
        if sec_key in seen_sections:
            continue
        seen_sections.add(sec_key)
        articles = sections.get(sec_key, [])
        for article in articles:
            title = _normalizar_titulo((article.get("title") or "").strip())
            title = title.strip("\"'“”«»")
            if ":" in title:
                rhs = title.split(":", 1)[1].strip(" .\"'“”")
                if len(rhs) >= 25:
                    title = rhs
            if _es_titular_de_cadena(title):
                break
        else:
            title = ""
        if title:
            # La cadena es un índice editorial, no debe exponer truncados ni conectores colgantes.
            if len(title) > 100:
                sentence = _re.split(r"(?<=[.!?])\s+", title, maxsplit=1)[0]
                if len(sentence) <= 100:
                    title = sentence
                else:
                    corte = title[:100].rsplit(" ", 1)[0].rstrip()
                    words = corte.split()
                    while words and words[-1].strip(".,;:!?").lower() in _TRAILING_INCOMPLETE_WORDS:
                        words.pop()
                    title = " ".join(words).rstrip(" .,;:…")
            parts.append(title)
    if not parts:
        return ""
    return " | ".join(parts[:4])[:340]


def _es_titular_de_cadena(title: str) -> bool:
    """Evita que la cadena destaque agenda o interés humano menor."""
    if not title or len(title) < 20:
        return False
    return not _re.search(
        r"\b(?:madre|hijo|hija|paseara|longevidad|charla|taller|"
        r"convocatoria|inscripci[oó]n|cumplea[nñ]os|viral)\b",
        title,
        _re.IGNORECASE,
    )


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


# ── Renderizado compartido ────────────────────────────────────────────────


def render_cierre_ancla(
    canal_link: str = CANAL_LINK,
    whatsapp_link: str = WHATSAPP_LINK,
    mp_alias: str = MP_ALIAS,
    *,
    con_separador: bool = False,
) -> str:
    """Genera el cierre ANCLA compartido por Telegram, WhatsApp y publish."""
    lineas = [
        "\U0001f4e2 INFORMATIVORAW",
        "Informaci\u00f3n cruda para gente cocida",
        "",
        f"\U0001f517 Telegram: {canal_link}",
        f"\U0001f4f1 WhatsApp: {whatsapp_link}",
        "",
        "\u2615 Apoy\u00e1 este proyecto:",
        f"   Mercado Pago: {mp_alias}",
        "   Escribinos con tu comprobante y te hacemos llegar tu membres\u00eda",
        "",
    ]
    if con_separador:
        lineas.append("\u2501" * 25)
    lineas.extend([
        "Reproduzca esta informaci\u00f3n, comp\u00e1rtala, reenv\u00edela, "
        "p\u00f3ngala a circular por todos los medios a su alcance.",
        "Nueve de cada diez est\u00e1n esperando este informativo.",
        "El terror se basa en la incomunicaci\u00f3n. Rompa el aislamiento.",
    ])
    return "\n".join(lineas)


def render_segundo_mensaje(
    data: dict,
    *,
    incluir_clima: bool = True,
    canal_link: str = CANAL_LINK,
    whatsapp_link: str = WHATSAPP_LINK,
    mp_alias: str = MP_ALIAS,
) -> str:
    """Genera el segundo mensaje: edición + clima (opcional) + fuentes + cierre ANCLA.

    Si el payload incluye ``_cierre``, lo devuelve directo como texto custom.
    """
    custom = data.get("_cierre")
    if custom and isinstance(custom, str) and custom.strip():
        return custom.strip()

    partes: list[str] = []
    if data.get("date"):
        partes.extend([f"\U0001f4f0 EDICI\u00d3N: {data['date']}", ""])

    if incluir_clima:
        try:
            from informativo_raw.publisher.clima_smn import generar_bloque_clima

            clima = generar_bloque_clima()
            if clima:
                partes.append(clima)
                partes.append("\u2501" * 37)
                partes.append("")
        except Exception:
            pass  # Si falla el SMN, no se bloquea la generación del cierre

    fuentes = extraer_fuentes(data)
    if fuentes:
        partes.append("\U0001f4ce FUENTES")
        for fuente in fuentes:
            partes.append(f"\u2022 {fuente}")
        partes.append("")
        partes.append("\u2501" * 37)
        partes.append("")

    partes.append(
        render_cierre_ancla(
            canal_link=canal_link,
            whatsapp_link=whatsapp_link,
            mp_alias=mp_alias,
        )
    )
    return "\n".join(partes)


def render_pasquin_body(
    data: dict,
    *,
    max_preview: int = 1100,
    fallback_truncar: bool = False,
    aliases: dict[str, str] | None = None,
    now: datetime | None = None,
) -> str:
    """Genera el cuerpo del pasquín (cabecera, cadena y secciones)."""
    now = now or datetime.now()
    header = f"\U0001f4f0 INFORMATIVORAW \u2014 {_format_fecha(now)}"
    cadena = generar_cadena(data, aliases)
    cadena_block = f"\U0001f4e2 CADENA: {cadena}" if cadena else ""

    items = []
    seen_sections: set[str] = set()
    sections = data.get("sections", {})
    claves = claves_seccion(sections, aliases)

    for sec in SECTION_ORDER:
        sec_real = claves.get(sec, sec)
        if sec_real in seen_sections:
            continue
        seen_sections.add(sec_real)
        articulos = sections.get(sec_real, [])
        if not articulos:
            continue

        if sec == "DEPORTES" and not tiene_deportes_arg(articulos):
            continue

        items.append((sec, sec_real, articulos))

    lines = [header]
    if cadena_block:
        lines.extend(["", cadena_block, ""])

    for sec, sec_real, articulos in items:
        emoji = SECTION_EMOJIS.get(sec, "\U0001f4f0")
        lines.extend(["", f"{emoji} {sec_real}", ""])

        for a in articulos:
            title = _normalizar_titulo(a.get("title") or "").upper()
            # No mostrar puntos suspensivos en el titular: si es muy largo,
            # conservar la parte informativa anterior a los dos puntos.
            if len(title) > 220 and ":" in title:
                title = title.split(":", 1)[0].rstrip(" .")
            preview = (a.get("preview") or "").strip()
            is_note = a.get("_note", False)
            markers = _markers(a) if not is_note else ""

            prefix = "\U0001f4dd" if is_note else "\U0001f539"
            # La deduplicación y las fuentes adicionales son metadata interna;
            # no deben contaminar el titular publicado.
            lines.append(f"{prefix} {title}{markers}")

            if preview and len(preview) > 20:
                cleaned = _limpiar_preview(preview)
                if cleaned:
                    truncated = _truncar_preview(cleaned, max_preview)
                    if not truncated and fallback_truncar:
                        truncated = _truncar(cleaned, max_preview)
                    if truncated:
                        lines.append(truncated)

            lines.append("")

    return "\n".join(lines)
