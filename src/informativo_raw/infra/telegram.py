"""Lectura y persistencia centralizada de credenciales Telegram."""

from __future__ import annotations

import os
from pathlib import Path

from informativo_raw.config import PUBLISHER_RUNTIME_DIR

TOKEN_PATH = PUBLISHER_RUNTIME_DIR / "telegram_token.txt"
CHAT_ID_PATH = PUBLISHER_RUNTIME_DIR / "chat_id.txt"


def read_telegram_token(token_path: Path | str | None = None) -> str | None:
    """Lee TELEGRAM_TOKEN del entorno o de runtime/publisher/telegram_token.txt."""
    token = os.environ.get("TELEGRAM_TOKEN")
    if token:
        return token.strip()
    path = Path(token_path) if token_path is not None else TOKEN_PATH
    if path.exists():
        content = path.read_text(encoding="utf-8").strip()
        if content:
            return content
    return None


def read_chat_id(chat_id_path: Path | str | None = None) -> str | None:
    """Lee TELEGRAM_CHAT_ID del entorno o del archivo indicado."""
    cid = os.environ.get("TELEGRAM_CHAT_ID")
    if cid:
        return cid.strip()
    path = Path(chat_id_path) if chat_id_path is not None else CHAT_ID_PATH
    if path.exists():
        content = path.read_text(encoding="utf-8").strip()
        return content or None
    return None


def write_chat_id(chat_id: str, chat_id_path: Path | str | None = None) -> None:
    """Persiste el chat_id en runtime/publisher/chat_id.txt."""
    path = Path(chat_id_path) if chat_id_path is not None else CHAT_ID_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(chat_id.strip(), encoding="utf-8")
