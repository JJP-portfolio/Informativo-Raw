#!/usr/bin/env python3
"""Formatea el JSON de pasquin_data a texto Telegram.

Uso:
  python3 -m informativo_raw.pasquin_data --limit 15 --json | python3 -m informativo_raw.publisher.formatear_pasquin > borrador.txt
  python3 -m informativo_raw.publisher.publish
"""

import json
import os
import sys
from datetime import datetime

from informativo_raw.config import DB_PATH, PUBLISHER_RUNTIME_DIR
from informativo_raw.hitl import HitlStore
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
    render_cierre_ancla,
    render_pasquin_body,
    render_segundo_mensaje,
)

TELEGRAM_MAX = 4096
MAX_PREVIEW = 1100  # fijo, sin reducción iterativa

# Compatibilidad con callers que siguen mandando "LOCALES" en payloads legacy.
_GENERIC_TO_INTERNAL = {"LOCALES": "ZONA OESTE"}


def _claves_seccion(sections: dict) -> dict[str, str]:
    return claves_seccion(sections, _GENERIC_TO_INTERNAL)


def _generar_cadena(data: dict) -> str:
    return generar_cadena(data, _GENERIC_TO_INTERNAL)


def _extraer_fuentes(data: dict) -> list[str]:
    return extraer_fuentes(data)


def generar_segundo_mensaje(data: dict) -> str:
    """Genera el segundo mensaje: edición + clima + fuentes + cierre ANCLA."""
    return render_segundo_mensaje(
        data,
        incluir_clima=True,
        canal_link=CANAL_LINK,
        whatsapp_link=WHATSAPP_LINK,
        mp_alias=MP_ALIAS,
    )


def generar_cierre(data: dict) -> str:
    """Genera el cierre ANCLA con datos de suscripción.

    Si el JSON tiene ``_cierre``, usa ese texto custom.
    """
    custom = data.get("_cierre")
    if custom and isinstance(custom, str) and custom.strip():
        return custom.strip()

    return render_cierre_ancla(
        canal_link=CANAL_LINK,
        whatsapp_link=WHATSAPP_LINK,
        mp_alias=MP_ALIAS,
        con_separador=True,
    )


def formatear(data: dict) -> str:
    """Genera el texto completo del pasquín en formato Telegram.

    Construye el texto con copetes normalizados. Si excede el límite de
    Telegram, publish.py lo particiona por bloques y palabras.
    """
    return render_pasquin_body(
        data,
        max_preview=MAX_PREVIEW,
        fallback_truncar=False,
        aliases=_GENERIC_TO_INTERNAL,
        now=datetime.now(),
    )


SEGUNDO_MENSAJE_PATH = os.path.join(str(PUBLISHER_RUNTIME_DIR), "segundo_mensaje.txt")


def main():
    data = json.load(sys.stdin)
    texto = formatear(data)
    segundo = generar_segundo_mensaje(data)
    if segundo:
        with open(SEGUNDO_MENSAJE_PATH, "w", encoding="utf-8") as f:
            f.write(segundo)
    hitl_data = data.get("_hitl") or {}
    if hitl_data.get("run_id"):
        try:
            HitlStore(DB_PATH).mark_rendered(
                hitl_data["run_id"], texto, segundo,
            )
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
    if segundo:
        sys.stderr.write("\n--SEGUNDO-MENSAJE--\n")
        sys.stderr.write(segundo + "\n")
        sys.stderr.write(f"\u2713 Segundo mensaje generado ({len(segundo)} caracteres) -> segundo_mensaje.txt\n")


if __name__ == "__main__":
    main()
