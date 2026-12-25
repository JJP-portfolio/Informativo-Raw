"""Tests unitarios para informativo_raw.publisher.investigacion_texto."""

import pytest

from informativo_raw.publisher.investigacion_texto import (
    clean_for_narrative,
    extract_web_urls,
    extract_x_urls,
    get_quote_from_linked,
    get_quote_from_transcription,
    is_continuation,
    summarize_ocr,
)


class TestExtractUrls:
    def test_extract_x_urls_filtra_puntuacion_y_deduplica(self):
        texto = (
            "Ver https://x.com/usuario/status/123., "
            "https://twitter.com/otro/status/456), "
            "duplicado https://x.com/usuario/status/123; "
            "y web https://ejemplo.org/nota y https://t.co/abc123"
        )
        urls = set(extract_x_urls(texto))
        assert urls == {
            "https://x.com/usuario/status/123",
            "https://twitter.com/otro/status/456",
        }

    def test_extract_web_urls_excluye_x_twitter_y_tco(self):
        texto = (
            "Fuente https://ejemplo.org/informe?a=1. "
            "Además (https://www.pagina.com.ar/nota) "
            "https://ejemplo.org/informe?a=1, "
            "https://x.com/a/1 https://twitter.com/b/2 https://t.co/xyz"
        )
        urls = set(extract_web_urls(texto))
        assert urls == {
            "https://ejemplo.org/informe?a=1",
            "https://www.pagina.com.ar/nota",
        }


class TestIsContinuation:
    @pytest.mark.parametrize(
        ("text", "prev_text", "esperado"),
        [
            ("", "", True),
            ("   ", "algo", True),
            ("https://x.com/usuario/status/123", "", True),
            ("Muy corto https://ejemplo.org", "", True),
            ("1) Primer punto con bastante detalle informativo adicional", "", True),
            ("2. Segundo punto con bastante detalle informativo adicional", "", True),
            ("Retomamos el hilo sobre el presupuesto educativo provincial", "previo", False),
            ("Volviendo al análisis de la causa judicial de esta semana", "previo", False),
            ("Más sobre los aumentos de tarifas anunciados para el sector", "previo", False),
            ("Y si viene un cambio en el calendario de sesiones del senado", "previo", False),
            ("Seguimos con este dato concreto de ayer", "mensaje anterior", True),
            ("Seguimos con este dato concreto de ayer", "", False),
            (
                "Este es un mensaje suficientemente largo y autónomo para abrir un bloque distinto del hilo",
                "mensaje anterior",
                False,
            ),
        ],
    )
    def test_casos_continuacion(self, text, prev_text, esperado):
        assert is_continuation(text, prev_text=prev_text) is esperado


class TestCleanForNarrative:
    def test_limpia_urls_numeracion_emojis_y_saltos(self):
        raw = "  2) Señaló   el informe 🚀\n\ncon datos de producción en Río Negro https://ejemplo.org/x  "
        limpio = clean_for_narrative(raw)
        assert "https://" not in limpio
        assert "🚀" not in limpio
        assert not limpio.startswith("2)")
        assert "\n\n" not in limpio
        assert limpio.startswith("Señaló")
        assert "Río Negro" in limpio

    def test_trunca_texto_mayor_a_250_en_limite_de_palabra(self):
        texto = " ".join(["economía"] * 40)
        res = clean_for_narrative(texto)
        assert res.endswith("...")
        assert len(res) <= 253
        assert res[:-3].endswith("economía")


class TestSummarizeOcr:
    def test_vacio(self):
        assert summarize_ocr("") == ""

    def test_omite_ui_y_frases_cortas(self):
        ocr = (
            "Ir a home ahora mismo para ver más secciones. "
            "Suscribite al diario digital gratis. "
            "Corto acá. "
            "La asamblea votó un paro de 48 horas en defensa del hospital público."
        )
        assert summarize_ocr(ocr) == "La asamblea votó un paro de 48 horas en defensa del hospital público."

    def test_trunca_oracion_larga(self):
        ocr = "La cooperativa de trabajadores " + " ".join(["producción"] * 25) + "."
        res = summarize_ocr(ocr, max_len=60)
        assert res.endswith("...")
        assert len(res) <= 63

    def test_fallback_si_ninguna_oracion_supera_filtro(self):
        ocr = "Buscar noticias rápidas. Home del portal."
        res = summarize_ocr(ocr, max_len=20)
        assert res.endswith("...")
        assert len(res) <= 23


class TestGetQuoteFromTranscription:
    def test_saltea_header_y_saludos(self):
        trans = (
            "[transcripción automática]\n"
            "Hola amigos, bienvenidos. "
            "Voy a contar algo. "
            "El presupuesto universitario cayó treinta puntos reales este año."
        )
        res = get_quote_from_transcription(trans)
        assert res == "El presupuesto universitario cayó treinta puntos reales este año."

    def test_trunca_cita_larga(self):
        trans = "La comisión interna denunció " + " ".join(["despidos"] * 40) + "."
        res = get_quote_from_transcription(trans, max_len=50)
        assert res.endswith("...")
        assert len(res) <= 53

    def test_fallback_primera_oracion_cuando_todas_se_omiten(self):
        trans = "Hola buen día. Vamos a revisar el informe."
        assert get_quote_from_transcription(trans) == "Hola buen día."


class TestGetQuoteFromLinked:
    def test_quita_prefijo_autor_y_urls(self):
        linked = "[@autor] El proyecto se debate mañana https://ejemplo.org/doc en comisión."
        assert get_quote_from_linked(linked) == "El proyecto se debate mañana  en comisión."

    def test_sin_prefijo_y_con_truncado(self):
        linked = "Documento técnico sobre tarifas eléctricas " + " ".join(["usuario"] * 30)
        res = get_quote_from_linked(linked, max_len=50)
        assert res.endswith("...")
        assert len(res) <= 53
