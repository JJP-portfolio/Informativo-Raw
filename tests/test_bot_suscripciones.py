"""Tests para bot_suscripciones.py — tier logic y filtros de rechazo.

Nota: Los handlers asincrónicos de Telegram no se testean aquí
(requieren mocking pesado). Este archivo cubre las funciones
puras: get_tier, get_tier_message, es_frase_magica.
"""

import os
import sys
import pytest
import tempfile
from unittest.mock import patch, MagicMock
from contextlib import suppress # For suppressing exceptions in tests


from informativo_raw.publisher.bot_suscripciones import (
    get_tier,
    get_tier_message,
    es_frase_magica,
    is_admin_configured,
    is_admin_stale,
    mark_admin_stale,
    save_admin_chat_id,
    load_admin_chat_id,
    ADMIN_FILE,
    STALE_SENTINEL_FILE,
    TIER_1_MAX,
    TIER_2_MAX,
    TIER_3_MAX,
    TIER_4_MAX,
    TIER_5_MAX,
)


# ── Admin detection Tests ────────────────────────────────────────────────────

class TestAdminDetection:
    """Tests para admin_chat_id detection, stale sentinel y configuración.

    Cada test crea su propio directorio temporal y monkeypatchea
    ADMIN_FILE y STALE_SENTINEL_FILE para no tocar archivos reales.
    """

    @pytest.fixture
    def tmp_admin_file(self, tmp_path, monkeypatch):
        """Redirige ADMIN_FILE y STALE_SENTINEL_FILE a un directorio temporal."""
        import informativo_raw.publisher.bot_suscripciones as bs
        test_admin = str(tmp_path / "admin_chat_id.txt")
        test_stale = str(tmp_path / "admin_chat_id.txt.stale")
        monkeypatch.setattr(bs, "ADMIN_FILE", test_admin)
        monkeypatch.setattr(bs, "STALE_SENTINEL_FILE", test_stale)
        return test_admin, test_stale

    def test_not_configured_initially(self, tmp_admin_file):
        """Sin archivo, is_admin_configured() es False."""
        assert is_admin_configured() is False

    def test_not_stale_initially(self, tmp_admin_file):
        """Sin archivo stale, is_admin_stale() es False."""
        assert is_admin_stale() is False

    def test_save_and_load(self, tmp_admin_file):
        """save_admin_chat_id + load_admin_chat_id roundtrip."""
        save_admin_chat_id(12345)
        assert load_admin_chat_id() == 12345

    def test_load_returns_none_if_empty(self, tmp_admin_file):
        """Archivo vacío → load_admin_chat_id() = None."""
        test_admin, _ = tmp_admin_file
        with open(test_admin, "w") as f:
            f.write("")
        assert load_admin_chat_id() is None

    def test_configured_after_save(self, tmp_admin_file):
        """is_admin_configured() True después de save."""
        save_admin_chat_id(999)
        assert is_admin_configured() is True

    def test_stale_after_mark(self, tmp_admin_file):
        """is_admin_stale() True después de mark_admin_stale()."""
        mark_admin_stale()
        assert is_admin_stale() is True

    def test_save_clears_stale(self, tmp_admin_file):
        """save_admin_chat_id() limpia el stale sentinel."""
        mark_admin_stale()
        assert is_admin_stale() is True
        save_admin_chat_id(555)
        assert is_admin_stale() is False
        assert is_admin_configured() is True

    def test_save_clears_stale_even_if_no_stale(self, tmp_admin_file):
        """save_admin_chat_id() no falla si no hay stale que limpiar."""
        save_admin_chat_id(777)
        assert load_admin_chat_id() == 777

# ── Constantes ───────────────────────────────────────────────────────────────

class TestConstantes:
    def test_tier_limites_coherentes(self):
        """Los límites de los tiers deben ser coherentes."""
        assert TIER_1_MAX < TIER_2_MAX < TIER_3_MAX < TIER_4_MAX < TIER_5_MAX
        assert TIER_5_MAX == 2599  # justo antes de 2600
        assert TIER_4_MAX == 1500


# --- Tests para Funciones Puras de Admin Detection ---
# Estas pruebas simulan el comportamiento de admin detection sin depender de fixtures complejos.

@pytest.fixture
def mock_admin_files(tmp_path, monkeypatch):
    """Provide mocked paths for admin files."""
    import informativo_raw.publisher.bot_suscripciones as bs
    admin_file = str(tmp_path / "admin_chat_id.txt")
    stale_file = str(tmp_path / "admin_chat_id.txt.stale")
    monkeypatch.setattr(bs, "ADMIN_FILE", admin_file)
    monkeypatch.setattr(bs, "STALE_SENTINEL_FILE", stale_file)
    return admin_file, stale_file

def test_is_admin_configured_true(mock_admin_files):
    admin_file, _ = mock_admin_files
    with open(admin_file, "w") as f:
        f.write("12345")
    assert is_admin_configured() is True

def test_is_admin_configured_false_no_file(mock_admin_files):
    assert is_admin_configured() is False

def test_is_admin_configured_false_empty_file(mock_admin_files):
    admin_file, _ = mock_admin_files
    with open(admin_file, "w") as f:
        f.write("")
    assert is_admin_configured() is False

def test_is_admin_stale_true(mock_admin_files):
    admin_file, stale_file = mock_admin_files
    with open(stale_file, "w") as f:
        f.write("1")
    assert is_admin_stale() is True

def test_is_admin_stale_false_no_file(mock_admin_files):
    assert is_admin_stale() is False

def test_mark_admin_stale_creates_file(mock_admin_files):
    admin_file, stale_file = mock_admin_files
    mark_admin_stale()
    assert os.path.exists(stale_file) is True

def test_save_clears_stale_file(mock_admin_files):
    admin_file, stale_file = mock_admin_files
    mark_admin_stale() # Create the stale file
    assert os.path.exists(stale_file) is True
    save_admin_chat_id(12345) # This should remove the stale file
    assert os.path.exists(stale_file) is False
    assert load_admin_chat_id() == 12345

def test_load_admin_chat_id_correctly(mock_admin_files):
    admin_file, _ = mock_admin_files
    with open(admin_file, "w") as f:
        f.write("67890")
    assert load_admin_chat_id() == 67890

def test_load_admin_chat_id_none_if_no_file(mock_admin_files):
    assert load_admin_chat_id() is None

def test_load_admin_chat_id_none_if_empty_file(mock_admin_files):
    admin_file, _ = mock_admin_files
    with open(admin_file, "w") as f:
        f.write("")
    assert load_admin_chat_id() is None


class TestIsAdmin:
    def _make_update(self, user_id=1, username=None):
        update = MagicMock()
        update.effective_user = MagicMock(id=user_id, username=username)
        return update

    def test_sin_usuario(self, mock_admin_files):
        import informativo_raw.publisher.bot_suscripciones as bs

        update = MagicMock()
        update.effective_user = None
        assert bs.is_admin(update) is False

    def test_match_por_chat_id_numerico(self, mock_admin_files, monkeypatch):
        import informativo_raw.publisher.bot_suscripciones as bs

        monkeypatch.setattr(bs, "ADMIN_USERNAME", "")
        save_admin_chat_id(4242)
        assert bs.is_admin(self._make_update(user_id=4242, username="cualquiera")) is True

    def test_username_vacio_no_autoriza(self, mock_admin_files, monkeypatch):
        import informativo_raw.publisher.bot_suscripciones as bs

        monkeypatch.setattr(bs, "ADMIN_USERNAME", "")
        assert bs.is_admin(self._make_update(user_id=99, username="")) is False
        assert bs.is_admin(self._make_update(user_id=99, username="admin")) is False

    def test_username_distinto_no_autoriza(self, mock_admin_files, monkeypatch):
        import informativo_raw.publisher.bot_suscripciones as bs

        monkeypatch.setattr(bs, "ADMIN_USERNAME", "miadmin")
        assert bs.is_admin(self._make_update(user_id=99, username="otro")) is False

    def test_username_igual_case_insensitive_autoriza(self, mock_admin_files, monkeypatch):
        import informativo_raw.publisher.bot_suscripciones as bs

        monkeypatch.setattr(bs, "ADMIN_USERNAME", "miadmin")
        assert bs.is_admin(self._make_update(user_id=99, username="MiAdmin")) is True


class TestEsFraseMagica:
    def test_substrings_cortos_rechazados(self):
        assert es_frase_magica("no") is False
        assert es_frase_magica("a") is False
        assert es_frase_magica("es") is False
        assert es_frase_magica("") is False
        assert es_frase_magica("   ") is False

    def test_frases_reales_aceptadas(self):
        assert es_frase_magica("es todo lo que tengo") is True
        assert es_frase_magica("Hola, es al único monto que llegó!") is True
        assert es_frase_magica("Perdón pero no puedo pagar más.") is True


class TestGetTier:
    @pytest.mark.parametrize(
        "monto,esperado",
        [
            (-10, 1),
            (0, 1),
            (1, 1),
            (100, 1),
            (101, 2),
            (500, 2),
            (501, 3),
            (1000, 3),
            (1001, 4),
            (1500, 4),
            (1501, 5),
            (2599, 5),
            (2600, 6),
            (5000, 6),
        ],
    )
    def test_limites_tiers(self, monto, esperado):
        assert get_tier(monto) == esperado


class TestGetTierMessage:
    @pytest.mark.parametrize("tier", [1, 2, 3, 4])
    def test_tiers_1_a_4_incluyen_pie(self, tier):
        msg = get_tier_message(tier)
        assert msg
        assert "papita pa'l loro" in msg

    @pytest.mark.parametrize("tier", [5, 6])
    def test_tiers_5_y_6_devuelven_vacio(self, tier):
        assert get_tier_message(tier) == ""


if __name__ == "__main__":
    pytest.main([__file__])
