"""Taxonomía canónica y normalización de secciones del pasquín."""

from __future__ import annotations

import re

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


def normalizar_clave_seccion(valor: str) -> str:
    """Colapsa espacios, '/' y '_' para comparar nombres de sección."""
    return re.sub(r"[\s/_]+", "_", valor.strip().upper()).strip("_")
