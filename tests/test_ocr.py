"""Tests para ocr.py — preprocesamiento de imágenes y OCR con tesseract.

Nota: preprocess() NO maneja errores internamente — deja propagar excepciones.
ocr() raisea FileNotFoundError si la imagen no existe, y deja propagar
excepciones de preprocess().
"""

import os
import pytest


from unittest.mock import patch, MagicMock
from PIL import Image, UnidentifiedImageError
from informativo_raw.publisher.ocr import preprocess, ocr


# ══════════════════════════════════════════════════════════
#  preprocess (usa PIL realmente)
# ══════════════════════════════════════════════════════════

class TestPreprocess:
    def test_preprocess_creates_file(self, tmp_path):
        """Preprocesamiento genera un archivo temporal."""
        src_img = tmp_path / "sample.png"
        img = Image.new("RGB", (100, 50), color="white")
        img.save(src_img)

        result = None
        try:
            result = preprocess(str(src_img))
            assert os.path.exists(result)
            assert result.endswith(".png")
        finally:
            if result and os.path.exists(result):
                os.remove(result)

    def test_preprocess_nonexistent_file(self):
        """Archivo inexistente propaga FileNotFoundError (no hay try/except)."""
        with pytest.raises((FileNotFoundError, OSError)):
            preprocess("/nonexistent/path/image.png")

    def test_preprocess_corrupt_image(self, tmp_path):
        """Imagen corrupta propaga excepción de PIL."""
        corrupt = tmp_path / "corrupt.png"
        corrupt.write_bytes(b"not an image")
        with pytest.raises(UnidentifiedImageError):
            preprocess(str(corrupt))

    def test_preprocess_empty_path(self):
        """Path vacío propaga FileNotFoundError."""
        with pytest.raises((FileNotFoundError, OSError, ValueError)):
            preprocess("")


# ══════════════════════════════════════════════════════════
#  ocr (mockea subprocess para evitar tesseract real)
# ══════════════════════════════════════════════════════════

class TestOcr:
    def test_ocr_success(self):
        """OCR exitoso devuelve texto (mockea subprocess y preprocess)."""
        mock_result = MagicMock()
        mock_result.returncode = 0
        mock_result.stderr = ""
        with (
            patch("informativo_raw.publisher.ocr.preprocess", return_value="/tmp/img_processed.png"),
            patch("subprocess.run", return_value=mock_result),
            patch("builtins.open", MagicMock()) as mock_file,
            patch("os.remove"),
            patch("os.path.exists", return_value=True),
            patch("tempfile.mkstemp", return_value=(0, "/tmp/ocr_test")),
            patch("os.close"),
        ):
            mock_file.return_value.__enter__.return_value.read.return_value = "texto extraído\n"
            result = ocr("/fake/path.png")
        assert result == "texto extraído"

    def test_ocr_invalid_path(self):
        """Path inválido raisea FileNotFoundError."""
        with pytest.raises(FileNotFoundError):
            ocr("/nonexistent/image.png")

    def test_ocr_empty_path(self):
        """Path vacío raisea FileNotFoundError."""
        with pytest.raises(FileNotFoundError):
            ocr("")

    def test_ocr_raw_mode(self):
        """Modo raw (sin preprocess) intenta tesseract directo."""
        mock_result = MagicMock()
        mock_result.returncode = 0
        mock_result.stderr = ""
        with (
            patch("subprocess.run", return_value=mock_result),
            patch("os.path.exists", return_value=True),
            patch("builtins.open", MagicMock()) as mock_file,
            patch("tempfile.mkstemp", return_value=(0, "/tmp/ocr_test")),
            patch("os.close"),
            patch("os.remove"),
        ):
            mock_file.return_value.__enter__.return_value.read.return_value = "raw text\n"
            result = ocr("/fake/path.png", raw=True)
        assert result == "raw text"

    def test_ocr_tesseract_not_found(self):
        """Si tesseract no está instalado, propaga FileNotFoundError."""
        with (
            patch("os.path.exists", return_value=True),
            patch("tempfile.mkstemp", return_value=(0, "/tmp/ocr_test")),
            patch("os.close"),
            patch("builtins.open", MagicMock()),
            patch("os.remove"),
            patch("subprocess.run", side_effect=FileNotFoundError("tesseract not found")),
            pytest.raises(FileNotFoundError),
        ):
            ocr("/fake/path.png", raw=True)
