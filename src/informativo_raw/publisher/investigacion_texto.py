"""Utilidades de texto para la publicación de investigaciones."""

import re


URL_REGEX = re.compile(r"https?://\S+")


def extract_x_urls(text: str) -> list[str]:
    """Extrae URLs de X/Twitter de un texto."""
    return list({
        match.group(0).rstrip(".,;\"'<>()[]")
        for match in URL_REGEX.finditer(text)
        if "x.com/" in match.group(0) or "twitter.com/" in match.group(0)
    })


def extract_web_urls(text: str) -> list[str]:
    """Extrae URLs web que no pertenecen a X/Twitter."""
    return list({
        match.group(0).rstrip(".,;\"'<>()[]")
        for match in URL_REGEX.finditer(text)
        if not any(host in match.group(0) for host in ("x.com/", "twitter.com/", "t.co/"))
    })


def is_continuation(text: str, prev_text: str = "") -> bool:
    """Determina si un tweet continúa el anterior."""
    value = text.strip()
    if not value:
        return True
    non_url = URL_REGEX.sub("", value).strip()
    if not non_url or len(non_url) < 20:
        return True
    if re.match(r"^\d+[)\.]\s", value):
        return True
    if re.match(r"^(Retomamos|Volviendo|Más\s+(sobre|de)|Y si viene)", value, re.I):
        return False
    if len(value) < 60 and prev_text:
        return True
    return False


def clean_for_narrative(text: str) -> str:
    """Limpia un tweet para incorporarlo a una narrativa."""
    value = URL_REGEX.sub("", text.strip()).strip()
    value = re.sub(r"^\d+[)\.]\s*", "", value).strip()
    value = re.sub(r"\n{2,}", "\n", value)
    value = re.sub(r'[^\x00-\x7FáéíóúñÁÉÍÓÚÑ\s\w,;:¡!¿?()\-"\'$%]', "", value)
    if len(value) > 250:
        value = value[:250].rsplit(" ", 1)[0] + "..."
    return value.strip()


def summarize_ocr(ocr_text: str, max_len: int = 150) -> str:
    """Extrae la oración más informativa de un texto OCR."""
    if not ocr_text:
        return ""
    sentences = re.split(r"(?<=[.!?])\s+", ocr_text.strip())
    for sentence in sentences:
        sentence = sentence.strip()
        if any(word in sentence.lower() for word in ("home", "buscar", "secciones", "suscribite")):
            continue
        if len(sentence) > 30:
            return sentence[:max_len].rsplit(" ", 1)[0] + "..." if len(sentence) > max_len else sentence
    first = ocr_text.strip()[:max_len]
    return first.rsplit(" ", 1)[0] + "..." if len(ocr_text) > max_len else first


def get_quote_from_transcription(transcription_text: str, max_len: int = 250) -> str:
    """Extrae una cita relevante de una transcripción."""
    text = transcription_text.split("\n", 1)[1] if "\n" in transcription_text else transcription_text
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    skip_words = ("hola", "bueno", "amigos", "compatriotas", "enemigos", "voy a", "vamos a", "buen día", "buenas")
    for sentence in sentences:
        sentence = sentence.strip()
        if not any(sentence.lower().startswith(word) for word in skip_words) and len(sentence) > 20:
            return sentence[:max_len].rsplit(" ", 1)[0] + "..." if len(sentence) > max_len else sentence
    return sentences[0].strip()[:max_len] if sentences else ""


def get_quote_from_linked(linked_text: str, max_len: int = 150) -> str:
    """Extrae el texto relevante de un tweet enlazado."""
    value = linked_text.split("] ", 1)[1] if "] " in linked_text else linked_text
    value = URL_REGEX.sub("", value).strip()
    return value[:max_len].rsplit(" ", 1)[0] + "..." if len(value) > max_len else value
