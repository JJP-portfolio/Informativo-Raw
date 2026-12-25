"""Utilidades puras de normalización y limpieza de texto."""

from __future__ import annotations

import html
import re
import unicodedata

_TRAILING_INCOMPLETE_WORDS = {
    "a", "al", "ante", "bajo", "como", "con", "contra", "cual", "cuando",
    "de", "del", "desde", "donde", "durante", "el", "en", "entre", "esa",
    "esas", "ese", "esos", "esta", "estas", "este", "estos", "fue", "gran",
    "hacia", "hasta", "la", "las", "le", "les", "lo", "los", "mas", "más",
    "mayor", "menor", "mi", "mis", "muy", "ni", "no", "nuevo", "nueva",
    "o", "otra", "otro", "para", "pero", "por", "primer", "primera", "que",
    "quien", "se", "según", "ser", "si", "sin", "sobre", "su", "sus", "tan",
    "tras", "un", "una", "unas", "uno", "unos", "y", "ya",
}


def sin_tildes(texto: str) -> str:
    """Quita marcas diacríticas (conserva mayúsculas/minúsculas)."""
    if not texto:
        return ""
    return "".join(
        ch for ch in unicodedata.normalize("NFKD", texto)
        if not unicodedata.combining(ch)
    )


def normalizar_texto(texto: str) -> str:
    """Normaliza Unicode y repara mojibake inequívoco de una sola pasada."""
    if not texto:
        return ""
    texto = unicodedata.normalize("NFC", str(texto))
    if re.search(r"(?:Ã.|Â.|â€|â€™|â€œ|â€¦)", texto):
        try:
            reparado = texto.encode("latin-1").decode("utf-8")
            if reparado.count("\ufffd") <= texto.count("\ufffd"):
                texto = reparado
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass
    return texto


def normalizar_titulo(texto: str) -> str:
    """Limpia firmas finales, comillas pegadas y espaciado en titulares."""
    texto = normalizar_texto(texto).strip()
    texto = re.sub(
        r'(?:(?<=[”"»])|\s+)\s*[Pp]or\s*[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+(?:\s+(?:y\s+)?[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+){1,4}\s*$',
        "",
        texto,
    )
    texto = re.sub(r'([A-ZÁÉÍÓÚÑa-záéíóúñ])([“«])', r'\1: \2', texto)
    texto = re.sub(r'([”»])([A-ZÁÉÍÓÚÑa-záéíóúñ])', r'\1 \2', texto)
    texto = re.sub(r"\s+([,.;:!?])", r"\1", texto)
    texto = re.sub(r"([.!?])(?=[A-ZÁÉÍÓÚÑ])", r"\1 ", texto)
    texto = re.sub(
        r"\b(enero|febrero|marzo|abril|mayo|junio|julio|agosto|"
        r"septiembre|octubre|noviembre|diciembre)(?=(?:el|la|los|las)\b)",
        r"\1 ",
        texto,
        flags=re.IGNORECASE,
    )
    return re.sub(r"\s+", " ", texto).strip()


def truncar(texto: str, max_len: int) -> str:
    """Trunca por palabra evitando cerrar en preposiciones o artículos."""
    texto = normalizar_texto(texto)
    if len(texto) <= max_len:
        return texto
    corte = texto[: max_len - 3].rsplit(" ", 1)[0].rstrip()
    words = corte.split()
    while words and words[-1].strip(".,;:!?").lower() in _TRAILING_INCOMPLETE_WORDS:
        words.pop()
    return " ".join(words).rstrip(" .,;:…") + "..."


def truncar_preview(texto: str, max_len: int) -> str:
    """Conserva solo oraciones completas dentro del límite del copete."""
    texto = normalizar_texto(texto).strip()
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


def limpiar_preview(text: str) -> str:
    """Elimina boilerplate de RSS/WordPress, datelines de agencia y firmas aisladas."""
    if not text:
        return ""
    text = normalizar_texto(html.unescape(text))
    text = re.sub(
        r'(?i)The post .+? first appeared on [^.\n]+\.?\s*$',
        '', text
    ).strip()
    text = re.sub(
        r'(?i)\s*The post .+? appeared first on [^.\n]+\.?\s*$',
        '', text
    ).strip()
    text = re.sub(
        r'(?is)\s*(?:\[\u2026\]|\[\.\.\.\])?\s*La entrada .+? se public[óo] primero en [^.\n]+\.?\s*$',
        '', text
    ).strip()
    text = re.sub(
        r'(?is)\s*(?:\[\u2026\]|\[\.\.\.\])\s*La entrada [^\n]+$',
        '', text
    ).strip()
    text = re.sub(
        r'(?im)^\s*La entrada .+? se public[óo] primero en [^\n]+$',
        '', text
    ).strip()
    text = re.sub(r'<[^>]+>', '', text)
    text = re.sub(r"\s+([,.;:!?])", r"\1", text)
    text = re.sub(r'([!?])(?=[A-ZÁÉÍÓÚÑ])', r'\1 ', text)
    text = re.sub(r"\s*(?:\[\u2026\]|\[\.\.\.\]|\u2026|\.\.\.)\s*$", "", text)
    text = re.sub(r"\s*(?:\[\u2026\]|\[\.\.\.\])\s*", " ", text)
    # Datelines de agencia con o sin coma y nombres multi-palabra entre paréntesis
    text = re.sub(
        r'^\s*[A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑa-záéíóúñ .,\'-]{1,40},?\s*\d{1,2}\s+(?:de\s+)?[A-Za-zÁÉÍÓÚÑáéíóúñ]+\.?\s*\([A-ZÁÉÍÓÚÑa-záéíóúñ0-9\s.]{2,25}\)\s*[–—\-]*\s*',
        '',
        text,
    )
    # Datelines simples ALL-CAPS al inicio (ej: "BRASILIA.– ", "WASHINGTON — ")
    text = re.sub(
        r'^\s*[A-ZÁÉÍÓÚÑÜÃÕÇ][A-ZÁÉÍÓÚÑÜÃÕÇ\s.,\'-]{2,34}'
        r'(?:\s*\.\s*[–—\-]+|\s+[–—\-]+|[–—])\s+',
        '',
        text,
    )
    # Fechas sueltas al inicio de copetes WordPress/FARCO (ej: "16 diciembre, 2026 ")
    text = re.sub(
        r'^\s*\d{1,2}\s+(?:de\s+)?(?:enero|febrero|marzo|abril|mayo|junio|'
        r'julio|agosto|septiembre|setiembre|octubre|noviembre|diciembre),?\s+\d{4}\s+',
        '',
        text,
        flags=re.I,
    )
    text = re.sub(r'^\s*\([^)]*\)\s*[–—\-]+\s*', '', text)
    text = re.sub(
        r'\s+(?:Por|por)\s+[^,\n]{2,100},\s*para\s*$',
        '',
        text,
    )
    # Firmas de autor aisladas o con agencia/ciudad en 1 o 2 líneas
    text = re.sub(
        r'(?is)^\s*(?:Por\s+)?[A-ZÁÉÍÓÚÑ][\wÁÉÍÓÚÑáéíóúñ\'’-]+(?:\s+[A-ZÁÉÍÓÚÑ][\wÁÉÍÓÚÑáéíóúñ\'’-]+){1,3}'
        r'(?:\s*[-–—]\s*[^\n.!?]{2,50})?(?:\s*\n\s*[-–—]\s*[^\n.!?]{2,50})?\s*$',
        '',
        text,
    )
    text = re.sub(
        r'(?is)^\s*Informe\s+(?:semanal|mensual|especial|t[ée]cnico)\s+de[^\n.!?]+[-–—]\s*$',
        '',
        text,
    )
    text = re.sub(r'(?im)^\s*[—-]\s*Corresponsal[^\n]*$', '', text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()
