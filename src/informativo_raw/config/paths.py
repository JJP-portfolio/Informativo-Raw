"""Filesystem locations shared by the pipeline."""

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]
PACKAGE_ROOT = Path(__file__).resolve().parents[1]
RUNTIME_DIR = Path(os.environ.get("INFORMATIVO_RAW_RUNTIME_DIR") or PROJECT_ROOT / "runtime")
PUBLISHER_RUNTIME_DIR = RUNTIME_DIR / "publisher"
RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
PUBLISHER_RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = str(RUNTIME_DIR / "noticias.db")
LOG_PATH = str(RUNTIME_DIR / "scraper.log")
FILTER_KEYWORDS_PATH = str(PROJECT_ROOT / "filter_keywords.yaml")
