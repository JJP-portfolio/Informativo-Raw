"""Formateo compartido de fechas en español."""

from __future__ import annotations

from datetime import datetime

MONTHS_ES = [
    "", "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]

WEEKDAYS_ES = [
    "lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo",
]


def formato_fecha_es(dt: datetime) -> str:
    """Devuelve 'lunes, 15 de junio de 2026'."""
    wd = WEEKDAYS_ES[dt.weekday()]
    return f"{wd}, {dt.day} de {MONTHS_ES[dt.month]} de {dt.year}"
