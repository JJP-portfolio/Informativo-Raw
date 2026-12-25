"""Compatibility facade for application configuration.

New code should import settings from the relevant submodule. Existing callers
can continue importing the historical names from ``informativo_raw.config``.
"""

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
from .multimedia import FFMPEG_CMD, WHISPER_MODEL, YT_DLP_CMD, _HAS_GPU, _detect_gpu

__all__ = [
    "CREDIBILITY_THRESHOLD",
    "DB_PATH",
    "ENABLE_CLASSIFIER",
    "FFMPEG_CMD",
    "FILTER_KEYWORDS_PATH",
    "LOG_PATH",
    "MAX_SCRAPE_WORKERS",
    "PACKAGE_ROOT",
    "PROJECT_ROOT",
    "PUBLISHER_RUNTIME_DIR",
    "RUNTIME_DIR",
    "SCRAPE_INTERVAL_MINUTES",
    "SOURCES",
    "TIER_SCRAPE_FREQUENCY",
    "TIMEOUT",
    "USER_AGENT",
    "WHISPER_MODEL",
    "YT_DLP_CMD",
    "_HAS_GPU",
    "_detect_gpu",
]
