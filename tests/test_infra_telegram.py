"""Tests para infra/telegram.py."""

from informativo_raw.infra.telegram import read_chat_id, read_telegram_token, write_chat_id


def test_read_telegram_token_env_y_archivo(tmp_path, monkeypatch):
    token_file = tmp_path / "telegram_token.txt"
    token_file.write_text("  tok-file  \n", encoding="utf-8")

    monkeypatch.setenv("TELEGRAM_TOKEN", "  tok-env ")
    assert read_telegram_token(token_file) == "tok-env"

    monkeypatch.delenv("TELEGRAM_TOKEN", raising=False)
    assert read_telegram_token(token_file) == "tok-file"

    token_file.write_text("   \n", encoding="utf-8")
    assert read_telegram_token(token_file) is None
    assert read_telegram_token(tmp_path / "inexistente.txt") is None


def test_chat_id_roundtrip(tmp_path, monkeypatch):
    cid_file = tmp_path / "nested" / "chat_id.txt"

    monkeypatch.setenv("TELEGRAM_CHAT_ID", " 999 ")
    assert read_chat_id(cid_file) == "999"

    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    assert read_chat_id(cid_file) is None

    write_chat_id(" 123456 \n", cid_file)
    assert read_chat_id(cid_file) == "123456"

    cid_file.write_text("", encoding="utf-8")
    assert read_chat_id(cid_file) is None
