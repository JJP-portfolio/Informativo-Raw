# ── Auto-registro de scrapers ──────────────────────────────────────────────
# Cada import ejecuta el decorador @register_source() de cada scraper,
# poblando el registro central en sources.base._source_registry.

import informativo_raw.sources.na  # noqa: F401
import informativo_raw.sources.ap  # noqa: F401
import informativo_raw.sources.efe  # noqa: F401
import informativo_raw.sources.prensalatina  # noqa: F401
import informativo_raw.sources.rss_generic  # noqa: F401
import informativo_raw.sources.html_scraper  # noqa: F401
import informativo_raw.sources.local_source  # noqa: F401
import informativo_raw.sources.wrapping_link  # noqa: F401
import informativo_raw.sources.chequeado  # noqa: F401
import informativo_raw.sources.anred  # noqa: F401
import informativo_raw.sources.c5n  # noqa: F401

import informativo_raw.sources.fm_transito  # noqa: F401
import informativo_raw.sources.reuters  # noqa: F401
import informativo_raw.sources.xinhua  # noqa: F401
import informativo_raw.sources.afp  # noqa: F401
import informativo_raw.sources.dpa  # noqa: F401
import informativo_raw.sources.linkedin  # noqa: F401 — DEPRECADO: no usado en ciclo activo
import informativo_raw.sources.senado  # noqa: F401
import informativo_raw.sources.casarosada  # noqa: F401
