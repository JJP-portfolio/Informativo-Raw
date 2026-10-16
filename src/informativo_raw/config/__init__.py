"""Compatibility facade for application configuration.

New code should import settings from the relevant submodule. Existing callers
can continue importing the historical names from ``informativo_raw.config``.
"""

import os

from .paths import (
    DB_PATH,
    FILTER_KEYWORDS_PATH,
    LOG_PATH,
    PACKAGE_ROOT,
    PROJECT_ROOT,
    PUBLISHER_RUNTIME_DIR,
    RUNTIME_DIR,
)
from .scraping import (
    ENABLE_CLASSIFIER,
    MAX_SCRAPE_WORKERS,
    SCRAPE_INTERVAL_MINUTES,
    TIER_SCRAPE_FREQUENCY,
    TIMEOUT,
    USER_AGENT,
)
from .editorial import CREDIBILITY_THRESHOLD
from .sources import SOURCES
from .multimedia import FFMPEG_CMD, YT_DLP_CMD, _detect_gpu

# Keep these compatibility attributes available to the existing config tests.
_HAS_GPU = _detect_gpu()
WHISPER_MODEL = os.environ.get("WHISPER_MODEL", "turbo" if _HAS_GPU else "tiny")
