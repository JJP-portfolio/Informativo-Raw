#!/usr/bin/env python3
"""Formatea el JSON de pasquin_data para distribución por WhatsApp.

Modos de uso:
  1. Manual: copiar la salida y pegar en un grupo o canal de WhatsApp.
  2. Automatizado: pipear a un flujo externo (ej. n8n + whatsapp-web.js).

Particiona el contenido en mensajes de máximo WHATSAPP_MAX caracteres,
cortando siempre en saltos de línea.

Uso:
  python3 -m informativo_raw.publisher.formatear_whatsapp < /tmp/pasquin_data.json
  python3 -m informativo_raw.pasquin_data --limit 15 --json | python3 -m informativo_raw.publisher.formatear_whatsapp
"""

import json
import sys
from datetime import datetime

from informativo_raw.publisher.formatear_utils import (
    CANAL_LINK as CANAL_LINK,
    INTERNAL_SECTIONS as INTERNAL_SECTIONS,
    MP_ALIAS as MP_ALIAS,
    SECTION_EMOJIS as SECTION_EMOJIS,
    SECTION_ORDER as SECTION_ORDER,
    WHATSAPP_LINK as WHATSAPP_LINK,
    claves_seccion,
    extraer_fuentes,
    generar_cadena,
    render_pasquin_body,
    render_segundo_mensaje,
)

WHATSAPP_MAX = 10000


def _claves_seccion(sections: dict) -> dict[str, str]:
    return claves_seccion(sections)


def _generar_cadena(data: dict) -> str:
    return generar_cadena(data)


def _extraer_fuentes(data: dict) -> list[str]:
    return extraer_fuentes(data)


def _generar_segundo_mensaje_whatsapp(data: dict) -> str:
    """Genera el segundo mensaje para WhatsApp: edición + clima + fuentes + cierre ANCLA."""
    return render_segundo_mensaje(
        data,
        incluir_clima=True,
        canal_link=CANAL_LINK,
        whatsapp_link=WHATSAPP_LINK,
        mp_alias=MP_ALIAS,
    )


def formatear_texto_completo(data: dict) -> str:
    """Genera el texto completo del pasquín para WhatsApp."""
    return render_pasquin_body(
        data,
        max_preview=1100,
        fallback_truncar=True,
        now=datetime.now(),
    )


def _particionar_mensajes(texto: str, max_chars: int) -> list[str]:
    """Particiona el texto en mensajes de hasta max_chars caracteres,
    cortando unicamente en saltos de linea (nunca a mitad de una linea)."""
    partes: list[str] = []
    while len(texto) > max_chars:
        corte = texto.rfind("\n", 0, max_chars)
        corte = max_chars if corte == -1 else corte + 1
        partes.append(texto[:corte].rstrip("\n"))
        texto = texto[corte:].lstrip("\n")
    if texto.strip():
        partes.append(texto.strip())
    return partes


def main():
    data = json.load(sys.stdin)

    # Pasquin (solo noticias, sin fuentes)
    texto_pasquin = formatear_texto_completo(data)

    # Segundo mensaje: fuentes + cierre ANCLA
    segundo = _generar_segundo_mensaje_whatsapp(data)

    # Combinar: pasquin y segundo mensaje como bloques separados
    # Cada bloque se particiona individualmente
    todos_los_mensajes = []

    # Particionar pasquin
    mensajes_pasquin = _particionar_mensajes(texto_pasquin, WHATSAPP_MAX)
    todos_los_mensajes.extend(mensajes_pasquin)

    # Particionar segundo mensaje
    mensajes_segundo = _particionar_mensajes(segundo, WHATSAPP_MAX)
    todos_los_mensajes.extend(mensajes_segundo)

    total_chars = 0
    for i, msg in enumerate(todos_los_mensajes, 1):
        if len(todos_los_mensajes) > 1:
            sys.stdout.write(f"({i}/{len(todos_los_mensajes)})\n")
        sys.stdout.write(msg)
        sys.stdout.write("\n")
        total_chars += len(msg)

    sys.stderr.write(f"WhatsApp: {len(todos_los_mensajes)} mensaje(s), {total_chars} caracteres totales\n")
    for i, msg in enumerate(todos_los_mensajes, 1):
        sys.stderr.write(f"  ({i}/{len(todos_los_mensajes)}): {len(msg)} caracteres (max {WHATSAPP_MAX})\n")


if __name__ == "__main__":
    main()
