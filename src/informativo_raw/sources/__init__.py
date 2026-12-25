# ── Auto-registro de scrapers ──────────────────────────────────────────────
# Cada import ejecuta el decorador @register_source() de cada scraper,
# poblando el registro central en sources.base._source_registry.

import informativo_raw.sources.na
import informativo_raw.sources.ap
import informativo_raw.sources.efe
import informativo_raw.sources.prensalatina
import informativo_raw.sources.rss_generic
import informativo_raw.sources.html_scraper
import informativo_raw.sources.local_source
import informativo_raw.sources.wrapping_link
import informativo_raw.sources.chequeado
import informativo_raw.sources.anred
import informativo_raw.sources.tiempoar
import informativo_raw.sources.xinhua
import informativo_raw.sources.linkedin
import informativo_raw.sources.senado
import informativo_raw.sources.casarosada  # noqa: F401
