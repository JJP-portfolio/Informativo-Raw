#!/usr/bin/env python3
"""Formatea JSON de pasquin_data.py a texto Telegram.

Usage:
  python3 ../noticias-raw/pasquin_data.py --limit 15 --json | python3 formatear_pasquin.py > borrador.txt
  python3 publish.py
"""

import json
import os
import sys
from datetime import datetime

from informativo_raw.publisher.formatear_utils import (
    _markers, _truncar, _format_fecha, _limpiar_preview,
    claves_seccion, generar_cadena, extraer_fuentes,
    SECTION_EMOJIS, SECTION_ORDER, INTERNAL_SECTIONS,
    tiene_deportes_arg,
)
from informativo_raw.publisher.clima_smn import generar_bloque_clima
from informativo_raw.config import DB_PATH
from informativo_raw.hitl import HitlStore

TELEGRAM_MAX = 4096
MAX_PREVIEW = 1100  # fijo, sin reducción iterativa
CANAL_LINK = "t.me/INFORMATIVORAW"
WHATSAPP_LINK = "https://chat.whatsapp.com/INFORMATIVORAW"

FOOTER = ""


# Compatibility helpers retained for existing callers.
_GENERIC_TO_INTERNAL = {"LOCALES": "ZONA OESTE"}


def _claves_seccion(sections: dict) -> dict[str, str]:
    return claves_seccion(sections, {"LOCALES": "ZONA OESTE"})


def _generar_cadena(data: dict) -> str:
    return generar_cadena(data, {"LOCALES": "ZONA OESTE"})


def _extraer_fuentes(data: dict) -> list[str]:
    return extraer_fuentes(data)


def generar_segundo_mensaje(data: dict) -> str:
    """Genera el segundo mensaje: fuentes + cierre ANCLA.

    Formato:
      📎 FUENTES
      • Fuente1
      • Fuente2

      ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
      📢 INFORMATIVORAW
      Información cruda para gente cocida
      ...

    Si el JSON tiene '_cierre', usa ese texto custom como segundo mensaje completo.
    """
    custom = data.get("_cierre")
    if custom and isinstance(custom, str) and custom.strip():
        return custom.strip()

    partes = []

    # Bloque de clima nacional (SMN)
    try:
        clima = generar_bloque_clima()
        if clima:
            partes.append(clima)
            partes.append("\u2501" * 37)
            partes.append("")
    except Exception:
        pass  # Si falla el SMN, no se incluye clima

    # Bloque de fuentes
    fuentes = _extraer_fuentes(data)
    if fuentes:
        partes.append("\U0001f4ce FUENTES")
        for f in fuentes:
            partes.append(f"\u2022 {f}")
        partes.append("")
        partes.append("\u2501" * 37)
        partes.append("")

    # Cierre ANCLA
    partes.append("\U0001f4e2 INFORMATIVORAW")
    partes.append("Informaci\u00f3n cruda para gente cocida")
    partes.append("")
    partes.append("\U0001f517 Telegram: " + CANAL_LINK)
    partes.append("\U0001f4f1 WhatsApp: " + WHATSAPP_LINK)
    partes.append("")
    partes.append("\u2615 Apoy\u00e1 este proyecto:")
    partes.append("   Mercado Pago: MP_ALIAS_PLACEHOLDER")
    partes.append("   Escribinos con tu comprobante y te hacemos llegar tu membres\u00eda")
    partes.append("")
    partes.append("Reproduzca esta informaci\u00f3n, comp\u00e1rtala, reenv\u00edela, "
                  "p\u00f3ngala a circular por todos los medios a su alcance.")
    partes.append("Nueve de cada diez est\u00e1n esperando este informativo.")
    partes.append("El terror se basa en la incomunicaci\u00f3n. Rompa el aislamiento.")

    return "\n".join(partes)


def generar_cierre(data: dict) -> str:
    """Genera el cierre ANCLA con datos de suscripcion.

    Si el JSON tiene '_cierre', usa ese texto custom.
    Si no, usa el template fijo con Mercado Pago + frase ANCLA.

    FORMATO REGLA (no modificar):
    - Header con slogan
    - Links a Telegram y WhatsApp
    - Donacion Mercado Pago
    - Cita ANCLA (Walsh) adaptada
    - NO incluir nada mas
    """
    custom = data.get("_cierre")
    if custom and isinstance(custom, str) and custom.strip():
        return custom.strip()

    return (
        "\U0001f4e2 INFORMATIVORAW\n"
        "Informaci\u00f3n cruda para gente cocida\n"
        "\n"
        "\U0001f517 Telegram: " + CANAL_LINK + "\n"
        "\U0001f4f1 WhatsApp: " + WHATSAPP_LINK + "\n"
        "\n"
        "\u2615 Apoy\u00e1 este proyecto:\n"
        "   Mercado Pago: MP_ALIAS_PLACEHOLDER\n"
        "   Escribinos con tu comprobante y te hacemos llegar tu membres\u00eda\n"
        "\n"
        "\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\n"
        "Reproduzca esta informaci\u00f3n, comp\u00e1rtala, reenv\u00edela, "
        "p\u00f3ngala a circular por todos los medios a su alcance.\n"
        "Nueve de cada diez est\u00e1n esperando este informativo.\n"
        "El terror se basa en la incomunicaci\u00f3n. Rompa el aislamiento."
    )


def formatear(data: dict) -> str:
    """Genera el texto completo del pasquin en formato Telegram.
    
    Ya NO reduce previews iterativamente — construye todo el texto
    con previews fijos de MAX_PREVIEW (500 chars). Si excede 4096,
    publish.py particiona al enviar.
    """
    now = datetime.now()

    header = f"\U0001f4f0 INFORMATIVORAW \u2014 {_format_fecha(now)}"
    cadena = _generar_cadena(data)
    cadena_block = f"\U0001f4e2 CADENA: {cadena}" if cadena else ""

    items = []
    seen_sections: set[str] = set()
    sections = data.get("sections", {})
    claves = _claves_seccion(sections)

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

        items.append(("section", sec, sec_real, articulos))

    lines = []
    lines.append(header)

    if cadena_block:
        lines.append("")
        lines.append(cadena_block)
        lines.append("")

    for _type, sec, sec_real, articulos in items:
        emoji = SECTION_EMOJIS.get(sec, "\U0001f4f0")
        sec_line = f"{emoji} {sec_real}"
        lines.append("")
        lines.append(sec_line)
        lines.append("")

        for a in articulos:
            title = (a.get("title") or "").strip().upper()
            title = _truncar(title, 120)
            preview = (a.get("preview") or "").strip()
            is_note = a.get("_note", False)
            markers = _markers(a) if not is_note else ""

            prefix = "\U0001f4dd" if is_note else "\U0001f539"
            cluster_tag = ""
            if a.get("_merged") and a.get("_cluster_size", 1) > 1:
                sources = a.get("_cluster_sources", [])
                n = len(sources)
                if n <= 3:
                    cluster_tag = f" [+{', '.join(sources)}]"
                else:
                    cluster_tag = f" [+{n} fuentes]"
            item_line = f"{prefix} {title}{markers}{cluster_tag}"
            lines.append(item_line)

            if preview and len(preview) > 20:
                cleaned = _limpiar_preview(preview)
                if cleaned:
                    lines.append(_truncar(cleaned, MAX_PREVIEW))

            lines.append("")

    return "\n".join(lines)


SEGUNDO_MENSAJE_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "segundo_mensaje.txt",
)


def main():
    data = json.load(sys.stdin)
    texto = formatear(data)
    hitl_data = data.get("_hitl") or {}
    if hitl_data.get("run_id"):
        try:
            HitlStore(DB_PATH).mark_rendered(hitl_data["run_id"], texto)
            sys.stderr.write(
                f"HITL listo para publicar: {hitl_data['run_id']}\n"
            )
        except ValueError as error:
            sys.stderr.write(f"HITL rechazó el borrador: {error}\n")
            raise
    sys.stdout.write(texto)
    sys.stdout.write("\n")
    sys.stderr.write(f"Pasquin: {len(texto)} caracteres\n")
    if len(texto) > TELEGRAM_MAX:
        sys.stderr.write(f"\u26a0 Advertencia: excede {TELEGRAM_MAX} chars ({len(texto)})\n")
    else:
        sys.stderr.write(f"\u2713 Cabe en 1 mensaje de Telegram ({TELEGRAM_MAX - len(texto)} libres)\n")

    # Generar segundo mensaje: clima + fuentes + cierre ANCLA
    segundo = generar_segundo_mensaje(data)
    if segundo:
        # Escribir a archivo para que publish.py lo lea
        with open(SEGUNDO_MENSAJE_PATH, "w", encoding="utf-8") as f:
            f.write(segundo)
        sys.stderr.write("\n--SEGUNDO-MENSAJE--\n")
        sys.stderr.write(segundo + "\n")
        sys.stderr.write(f"\u2713 Segundo mensaje generado ({len(segundo)} caracteres) -> segundo_mensaje.txt\n")


if __name__ == "__main__":
    main()
