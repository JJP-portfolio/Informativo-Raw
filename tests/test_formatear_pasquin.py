"""Tests para formatear_pasquin.py — formateo Telegram y emojis correctos."""

import os
import json

from datetime import datetime
from unittest.mock import patch

import pytest
from informativo_raw.publisher.formatear_pasquin import (
    formatear, SECTION_EMOJIS, SECTION_ORDER, generar_cierre,
    generar_segundo_mensaje, _extraer_fuentes,
)
from informativo_raw.publisher.formatear_utils import (
    _limpiar_preview, _normalizar_texto, _normalizar_titulo, _truncar_preview,
)


# ── Carga del JSON real usado en el último pasquin ──────────────────────────
_FIXTURE_PATH = os.path.join(os.path.dirname(__file__), "fixtures", "pasquin_final.json")
with open(_FIXTURE_PATH, encoding="utf-8") as f:
    PAYLOAD_REAL = json.load(f)


# ══════════════════════════════════════════════════════════════════════════════
# Emojis correctos (según AGENTS.md)
# ══════════════════════════════════════════════════════════════════════════════

def test_emoji_nacionales():
    """NACIONALES → 🇦🇷"""
    assert SECTION_EMOJIS["NACIONALES"] == "\U0001f1e6\U0001f1f7"

def test_emoji_provincial_amba():
    """PROVINCIAL_AMBA → 🏛️ (NO 📍)"""
    assert SECTION_EMOJIS["PROVINCIAL_AMBA"] == "\U0001f3db\ufe0f"

def test_emoji_internacionales():
    """INTERNACIONALES → 🌐"""
    assert SECTION_EMOJIS["INTERNACIONALES"] == "\U0001f310"

def test_emoji_zona_oeste():
    """ZONA OESTE → 📍"""
    assert SECTION_EMOJIS["ZONA OESTE"] == "\U0001f4cd"

def test_emoji_deportes():
    """DEPORTES → ⚽"""
    assert SECTION_EMOJIS["DEPORTES"] == "\u26bd"

def test_emoji_verificacion():
    """VERIFICACION → 🔍 (NO ✅)"""
    assert SECTION_EMOJIS["VERIFICACION"] == "\U0001f50d"

def test_emoji_clima():
    """CLIMA → 🌤️ (mantenido en SECTION_EMOJIS por backward compat)"""
    assert SECTION_EMOJIS["CLIMA"] == "\U0001f324\ufe0f"

def test_emoji_general():
    """GENERAL → 📰"""
    assert SECTION_EMOJIS["GENERAL"] == "\U0001f4f0"


# ══════════════════════════════════════════════════════════════════════════════
# LOCALES eliminado
# ══════════════════════════════════════════════════════════════════════════════

def test_locales_no_en_section_order():
    """LOCALES no debe estar en SECTION_ORDER."""
    assert "LOCALES" not in SECTION_ORDER

def test_locales_no_en_emojis():
    """LOCALES no debe estar en SECTION_EMOJIS."""
    assert "LOCALES" not in SECTION_EMOJIS


# ══════════════════════════════════════════════════════════════════════════════
# Formateo con datos reales (mock datetime)
# ══════════════════════════════════════════════════════════════════════════════

@patch("informativo_raw.publisher.formatear_pasquin.datetime")
def test_formateo_con_payload_real(mock_datetime):
    """El formateo con el JSON real produce output válido."""
    mock_datetime.now.return_value = datetime(2026, 6, 24, 10, 0, 0)
    mock_datetime.side_effect = lambda *a, **kw: datetime(*a, **kw)

    resultado = formatear(PAYLOAD_REAL)
    assert resultado, "El resultado no debe estar vacío"
    assert len(resultado) > 100, "Debe tener contenido sustancial"

def test_header_informativo_raw():
    """El texto empieza con 📰 INFORMATIVORAW."""
    with patch("informativo_raw.publisher.formatear_pasquin.datetime") as mock:
        mock.now.return_value = datetime(2026, 6, 24, 10, 0, 0)
        mock.side_effect = lambda *a, **kw: datetime(*a, **kw)
        resultado = formatear(PAYLOAD_REAL)
        assert resultado.startswith("\U0001f4f0 INFORMATIVORAW")

def test_secciones_presentes():
    """Las secciones del payload aparecen en el output."""
    with patch("informativo_raw.publisher.formatear_pasquin.datetime") as mock:
        mock.now.return_value = datetime(2026, 6, 24, 10, 0, 0)
        mock.side_effect = lambda *a, **kw: datetime(*a, **kw)
        resultado = formatear(PAYLOAD_REAL)

    # Buscar emojis de secciones
    assert "\U0001f1e6\U0001f1f7" in resultado  # NACIONALES
    assert "\U0001f3db\ufe0f" in resultado      # PROVINCIAL_AMBA
    assert "\U0001f310" in resultado             # INTERNACIONALES
    assert "\U0001f50d" in resultado             # VERIFICACION

def test_no_hay_emoji_incorrecto():
    """📍 NO debe aparecer como emoji de sección incorrecto."""
    with patch("informativo_raw.publisher.formatear_pasquin.datetime") as mock:
        mock.now.return_value = datetime(2026, 6, 24, 10, 0, 0)
        mock.side_effect = lambda *a, **kw: datetime(*a, **kw)
        resultado = formatear(PAYLOAD_REAL)

    # 📍 should NOT be used for NACIONALES or INTERNACIONALES
    assert "\U0001f4cd NACIONALES" not in resultado
    assert "\U0001f4cd INTERNACIONALES" not in resultado
    assert "\U0001f4cd PROVINCIAL" not in resultado  # PROVINCIAL uses 🏛️

def test_no_hay_numeracion():
    """Los artículos NO tienen numeración 1) 2) 3), solo 🔹."""
    with patch("informativo_raw.publisher.formatear_pasquin.datetime") as mock:
        mock.now.return_value = datetime(2026, 6, 24, 10, 0, 0)
        mock.side_effect = lambda *a, **kw: datetime(*a, **kw)
        resultado = formatear(PAYLOAD_REAL)

    import re
    numeros = re.findall(r'^\d+\)', resultado, re.MULTILINE)
    assert len(numeros) == 0, f"Hay numeración residual: {numeros}"

def test_no_excede_maximo():
    """El output no supera TELEGRAM_MAX (4096)."""
    from informativo_raw.publisher.formatear_pasquin import TELEGRAM_MAX
    with patch("informativo_raw.publisher.formatear_pasquin.datetime") as mock:
        mock.now.return_value = datetime(2026, 6, 24, 10, 0, 0)
        mock.side_effect = lambda *a, **kw: datetime(*a, **kw)
        resultado = formatear(PAYLOAD_REAL)
        assert len(resultado) <= TELEGRAM_MAX


def test_preview_no_termina_en_conector():
    texto = "La empresa anunció una inversión para construir infraestructura y ampliar el proyecto"
    resultado = _truncar_preview(texto, 48)
    assert resultado == ""


def test_preview_limpia_credito_incompleto():
    texto = "El proyecto avanza en la cordillera. Por Leandro Porcel, para"
    assert _limpiar_preview(texto) == "El proyecto avanza en la cordillera."


def test_preview_elimina_credito_cms():
    texto = "La nota explica el tema. The post La nota appeared first on LatFem."
    assert _limpiar_preview(texto) == "La nota explica el tema."


def test_normaliza_mojibake_y_titulo_pegado():
    assert _normalizar_texto("estratÃ©gica") == "estratégica"
    assert _normalizar_titulo("SeptiembreEL primero.Microsoft") == (
        "Septiembre EL primero. Microsoft"
    )


def test_preview_cortado_en_limite_busca_ultima_oracion():
    texto = "La primera oración está completa. " + ("Contenido adicional " * 35)
    texto = texto[:500]
    resultado = _truncar_preview(texto, 1100)
    assert "La primera oración está completa." in resultado
    assert not resultado.endswith("...")


def test_preview_sin_oracion_completa_se_omite():
    texto = "Contenido incompleto " * 100
    assert _truncar_preview(texto, 300) == ""


def test_preview_ya_truncado_conserva_oracion_completa():
    texto = "La primera oración está completa. Contenido que quedó cortado..."
    assert _truncar_preview(texto, 1100) == "La primera oración está completa."


def test_titulo_separa_puntuacion_pegada():
    resultado = formatear({
        "date": "viernes, 16 de octubre de 2026",
        "sections": {
            "DEPORTES": [{
                "title": "Día Mundial del Pan: ¿cuántas variantes existen?Es uno",
                "preview": "",
            }],
        },
    })
    assert "EXISTEN? ES UNO" in resultado


def test_cadena_separa_puntuacion_pegada():
    from informativo_raw.publisher.formatear_utils import generar_cadena
    resultado = generar_cadena({
        "sections": {
            "NACIONALES": [{
                "title": "Día Mundial del Pan: ¿cuántas variantes existen?Es uno",
            }],
        },
    })
    assert "? Es uno" in resultado


def test_cadena_no_expone_truncado():
    from informativo_raw.publisher.formatear_utils import generar_cadena
    resultado = generar_cadena({
        "sections": {
            "NACIONALES": [{
                "title": "Título muy largo: estudiantes preparan una movilización nacional "
                          "con actividades en distintas facultades y universidades",
            }],
        },
    })
    assert "..." not in resultado
    assert resultado.startswith("estudiantes preparan una movilización nacional")


def test_titulo_largo_no_se_trunca_con_puntos_suspensivos():
    data = {
        "date": "sábado 17/10/2026",
        "sections": {
            "NACIONALES": [{
                "title": (
                    "En el Día de la Lealtad, Cristina Kirchner hizo sacar un "
                    "comunicado al PJ en el que la compara con Perón y cuestiona "
                    "el régimen de visitas: ni siquiera se aplica"
                ),
                "preview": "El Partido Justicialista difundió un comunicado.",
            }],
        },
    }
    resultado = formatear(data)
    assert "..." not in resultado


def test_cadena_omite_interes_humano_menor():
    from informativo_raw.publisher.formatear_utils import generar_cadena
    resultado = generar_cadena({
        "sections": {
            "NACIONALES": [
                {"title": "La madre que fue condenada por dejar que su hijo paseara solo"},
                {"title": "El Congreso debate una nueva ley de financiamiento"},
            ],
        },
    })
    assert resultado.startswith("El Congreso debate")


def test_metadata_deduplicacion_no_se_publica():
    texto = formatear({
        "date": "viernes, 16 de octubre de 2026",
        "sections": {
            "NACIONALES": [{
                "title": "Una noticia importante sobre el Congreso",
                "preview": "El Congreso debatió una nueva iniciativa.",
                "_merged": True,
                "_cluster_size": 2,
                "_cluster_sources": ["ANRED", "INFOGREMIALES"],
            }],
        },
    })
    assert "[+ANRED" not in texto
    assert "INFOGREMIALES" not in texto


def test_preview_limpia_puntos_suspensivos_y_espacios():
    resultado = _limpiar_preview("El funcionario explicó el plan . La medida sigue […]")
    assert resultado == "El funcionario explicó el plan. La medida sigue"


def test_preview_limpia_boilerplate_wordpress_espanol():
    texto = (
        "Las fuerzas federales de Irak regresarán a la región del Kurdistán para asumir "
        "el control de yacimientos petrolíferos, […] La entrada Medio Oriente. Bagdad "
        "recuperará control se publicó primero en Resumen Latinoamericano."
    )
    resultado = _limpiar_preview(texto)
    assert "La entrada" not in resultado
    assert "[…]" not in resultado
    assert "Kurdistán" in resultado


def test_normalizar_titulo_limpia_comillas_pegadas_y_firma_final():
    from informativo_raw.publisher.formatear_utils import _normalizar_titulo
    raw = 'Mario Riorda, especialista en comunicación política“Se hablaba de la ola de ultraderecha”PorNatalia Aruguete y Bárbara Schijman'
    limpio = _normalizar_titulo(raw)
    assert "PorNatalia" not in limpio
    assert "Schijman" not in limpio
    assert 'política: “Se hablaba' in limpio




def test_preview_elimina_firma_de_corresponsal():
    texto = "Andrés Gil\n—Corresponsal en Washington"
    assert _limpiar_preview(texto) == ""


def test_preview_elimina_dateline_europapress_y_firmas_compuestas():
    assert _limpiar_preview("BRUSELAS 23 Nov. (EUROPA PRESS) -") == ""
    assert _limpiar_preview("Susana Lara - Agencia Tierra Viva\n —Rio Negro") == ""
    assert _limpiar_preview("Nadia Luna—Antalya, Turquía") == ""
    assert _limpiar_preview(
        "Informe semanal del Instituto para el Desarrollo Social Argentino - IDeSA -"
    ) == ""


def test_clima_smn_traduce_strings_truncados_wttr():
    from informativo_raw.publisher.clima_smn import _traducir_wttr_desc
    assert _traducir_wttr_desc("Patchy light rain in area with thun") == "Lluvia ligera con tormenta"
    assert _traducir_wttr_desc("Partly cloudy") == "Parcialmente nublado"


def test_segundo_mensaje_identifica_edicion():
    with patch("informativo_raw.publisher.clima_smn.generar_bloque_clima", return_value=""):
        msg = generar_segundo_mensaje({
            "date": "viernes, 16 de octubre de 2026",
            "sections": {"NACIONALES": [{"title": "A", "source": "ANRED"}]},
        })
    assert "📰 EDICIÓN: viernes, 16 de octubre de 2026" in msg


# ══════════════════════════════════════════════════════════════════════════════
# Section ORDER (sin LOCALES, con GENERAL al final)
# ══════════════════════════════════════════════════════════════════════════════

def test_section_order_no_tiene_clima():
    """CLIMA no debe estar en SECTION_ORDER (movido a segundo mensaje)."""
    assert "CLIMA" not in SECTION_ORDER

def test_section_order_tiene_general():
    """GENERAL debe estar en SECTION_ORDER."""
    assert "GENERAL" in SECTION_ORDER


# ══════════════════════════════════════════════════════════════════════════════
# Cadena (resumen)
# ══════════════════════════════════════════════════════════════════════════════

def test_cadena_generada():
    """El output incluye CADENA con los primeros titulares."""
    with patch("informativo_raw.publisher.formatear_pasquin.datetime") as mock:
        mock.now.return_value = datetime(2026, 6, 24, 10, 0, 0)
        mock.side_effect = lambda *a, **kw: datetime(*a, **kw)
        resultado = formatear(PAYLOAD_REAL)
        assert "CADENA:" in resultado

def test_cadena_custom_en_json():
    """Si el JSON tiene _cadena, se usa en lugar del auto-generado."""
    payload = dict(PAYLOAD_REAL)
    cadena_test = "Noticia de prueba para verificar la cadena custom."
    payload["_cadena"] = cadena_test

    with patch("informativo_raw.publisher.formatear_pasquin.datetime") as mock:
        mock.now.return_value = datetime(2026, 6, 24, 10, 0, 0)
        mock.side_effect = lambda *a, **kw: datetime(*a, **kw)
        resultado = formatear(payload)
        assert cadena_test in resultado


# ══════════════════════════════════════════════════════════════════════════════
# Cierre ANCLA
# ══════════════════════════════════════════════════════════════════════════════

def test_generar_cierre_default():
    """generar_cierre() sin _cierre produce el template por defecto."""
    cierre = generar_cierre({})
    assert "INFORMATIVORAW" in cierre
    assert "MP_ALIAS_PLACEHOLDER" in cierre
    assert "Reproduzca esta información" in cierre
    assert "Nueve de cada diez están esperando este informativo" in cierre
    assert "Rompa el aislamiento" in cierre

def test_generar_cierre_custom():
    """generar_cierre() con _cierre usa el texto custom."""
    cierre = generar_cierre({"_cierre": "Cierre personalizado"})
    assert cierre == "Cierre personalizado"

def test_generar_cierre_no_incluye_pasquin():
    """El cierre NO debe contener contenido del pasquin."""
    cierre = generar_cierre({})
    assert "🔹" not in cierre


# ══════════════════════════════════════════════════════════════════════════════
# Segundo mensaje (fuentes + cierre)
# ══════════════════════════════════════════════════════════════════════════════

def test_extraer_fuentes_basico():
    """_extraer_fuentes extrae fuentes unicas ordenadas."""
    data = {
        "sections": {
            "NACIONALES": [
                {"title": "A", "source": "ANRed"},
                {"title": "B", "source": "PAGINA12"},
            ],
            "INTERNACIONALES": [
                {"title": "C", "source": "ANRed, CRONICA"},
            ],
        }
    }
    assert _extraer_fuentes(data) == ["ANRED", "CRONICA", "PAGINA12"]


def test_extraer_fuentes_sin_fuentes():
    """_extraer_fuentes con articulos sin source devuelve lista vacia."""
    data = {"sections": {"NACIONALES": [{"title": "A"}]}}
    assert _extraer_fuentes(data) == []


def test_extraer_fuentes_sin_sections():
    """_extraer_fuentes con data vacia devuelve lista vacia."""
    assert _extraer_fuentes({}) == []


def test_generar_segundo_mensaje_incluye_fuentes():
    """generar_segundo_mensaje incluye bloque de fuentes."""
    data = {
        "sections": {
            "NACIONALES": [
                {"title": "A", "source": "ANRed"},
                {"title": "B", "source": "PAGINA12"},
            ],
        }
    }
    with patch("informativo_raw.publisher.clima_smn.generar_bloque_clima", return_value=""):
        msg = generar_segundo_mensaje(data)
    assert "📎 FUENTES" in msg
    assert "• ANRED" in msg
    assert "• PAGINA12" in msg
    assert "INFORMATIVORAW" in msg
    assert "Información cruda para gente cocida" in msg
    assert "Rompa el aislamiento" in msg


def test_generar_segundo_mensaje_sin_fuentes():
    """generar_segundo_mensaje sin fuentes solo muestra cierre."""
    with patch("informativo_raw.publisher.clima_smn.generar_bloque_clima", return_value=""):
        msg = generar_segundo_mensaje({"sections": {"NACIONALES": [{"title": "A"}]}})
    assert "📎 FUENTES" not in msg
    assert "INFORMATIVORAW" in msg


def test_generar_segundo_mensaje_custom_cierre():
    """generar_segundo_mensaje con _cierre usa el texto custom."""
    msg = generar_segundo_mensaje({"_cierre": "Custom"})
    assert msg == "Custom"


def test_segundo_mensaje_no_tiene_fuentes_en_primer_msg():
    """El pasquin (formatear) NO debe tener bloque de fuentes."""
    texto = formatear(PAYLOAD_REAL)
    assert "FUENTES:" not in texto
    assert "📎 FUENTES" not in texto


def test_preview_elimina_dateline_simple_all_caps_193717():
    assert _limpiar_preview(
        "BRASILIA.– El presidente Luiz Inacio Lula da Silva declaró este domingo."
    ) == "El presidente Luiz Inacio Lula da Silva declaró este domingo."
    assert _limpiar_preview(
        "WASHINGTON — La Casa Blanca anunció nuevas medidas económicas."
    ) == "La Casa Blanca anunció nuevas medidas económicas."
    assert _limpiar_preview(
        "BUENOS AIRES. – El Gobierno convocó a sesiones extraordinarias."
    ) == "El Gobierno convocó a sesiones extraordinarias."
    assert _limpiar_preview(
        "SÃO PAULO – El ministro confirmó el acuerdo comercial."
    ) == "El ministro confirmó el acuerdo comercial."
    assert _limpiar_preview(
        "NUEVA YORK.- Las acciones abrieron en alza este lunes."
    ) == "Las acciones abrieron en alza este lunes."
    # No debe alterar prosa ni códigos con dígitos/dos puntos
    assert _limpiar_preview(
        "COVID-19: qué cambió en el sistema de salud público."
    ) == "COVID-19: qué cambió en el sistema de salud público."


def test_metadatos_editoriales_internos_no_se_publican():
    texto = formatear({
        "date": "domingo, 20 de diciembre de 2026",
        "sections": {
            "NACIONALES": [{
                "title": "Cooperativa textil recuperó puestos de trabajo",
                "preview": "La asamblea de trabajadores confirmó la continuidad productiva.",
                "score_editorial": 72.5,
                "blindspot": True,
            }],
        },
    })
    assert "72.5" not in texto
    assert "score_editorial" not in texto
    assert "blindspot" not in texto.lower()


def test_cierre_y_segundo_mensaje_centralizados_sin_drift():
    from informativo_raw.publisher import formatear_pasquin, formatear_utils, formatear_whatsapp

    assert formatear_pasquin.CANAL_LINK == formatear_utils.CANAL_LINK
    assert formatear_pasquin.WHATSAPP_LINK == formatear_utils.WHATSAPP_LINK
    assert formatear_pasquin.MP_ALIAS == formatear_utils.MP_ALIAS
    assert formatear_whatsapp.CANAL_LINK == formatear_utils.CANAL_LINK
    assert formatear_whatsapp.WHATSAPP_LINK == formatear_utils.WHATSAPP_LINK
    assert formatear_whatsapp.MP_ALIAS == formatear_utils.MP_ALIAS

    cierre = formatear_utils.render_cierre_ancla()
    assert "Escribinos con tu comprobante y te hacemos llegar tu membresía" in cierre
    assert "Mandanos el comprobante" not in cierre

    data = {
        "date": "domingo, 20 de diciembre de 2026",
        "sections": {"NACIONALES": [{"title": "Nota de prueba", "source": "ANRED"}]},
    }
    segundo_sin_clima = formatear_utils.render_segundo_mensaje(data, incluir_clima=False)
    assert "📰 EDICIÓN: domingo, 20 de diciembre de 2026" in segundo_sin_clima
    assert "📎 FUENTES" in segundo_sin_clima
    assert "• ANRED" in segundo_sin_clima
    assert "Escribinos con tu comprobante y te hacemos llegar tu membresía" in segundo_sin_clima

    with patch("informativo_raw.publisher.clima_smn.generar_bloque_clima", return_value=""):
        wa_segundo = formatear_whatsapp._generar_segundo_mensaje_whatsapp(data)
        tg_segundo = formatear_pasquin.generar_segundo_mensaje(data)
    assert wa_segundo == tg_segundo


def test_render_pasquin_body_fallback_truncar_en_whatsapp():
    from informativo_raw.publisher.formatear_utils import render_pasquin_body
    from informativo_raw.publisher.formatear_whatsapp import formatear_texto_completo

    # Preview sin punto final: Telegram lo omite, WhatsApp hace fallback con _truncar
    payload = {
        "sections": {
            "NACIONALES": [{
                "title": "Titular de prueba sin punto en copete",
                "preview": "Texto suficientemente largo para pasar el umbral pero sin puntuación final",
            }],
        },
    }
    tg_body = render_pasquin_body(payload, fallback_truncar=False, now=datetime(2026, 12, 20, 10, 0))
    wa_body = formatear_texto_completo(payload)

    assert "Texto suficientemente largo" not in tg_body
    assert "Texto suficientemente largo" in wa_body


def test_main_renderiza_y_marca_hitl_rendered(tmp_path, monkeypatch, capsys):
    """main() escribe segundo_mensaje.txt y sella el run HITL aprobado."""
    import io
    import sys

    from informativo_raw.hitl import HitlStore
    from informativo_raw.publisher import formatear_pasquin as fp

    db_file = str(tmp_path / "hitl.db")
    segundo_file = tmp_path / "segundo_mensaje.txt"
    hitl = HitlStore(db_file)
    run = hitl.create_run([1])
    hitl.record_decision(run["run_id"], 1, "include")
    hitl.approve(run["run_id"])

    payload = {
        "date": "domingo, 20 de diciembre de 2026",
        "sections": {
            "NACIONALES": [{
                "id": 1,
                "title": "Cooperativa recuperó puestos de trabajo",
                "preview": "La asamblea confirmó la continuidad productiva.",
                "source": "ANRED",
            }],
        },
        "_hitl": {"run_id": run["run_id"]},
    }
    monkeypatch.setattr(fp, "DB_PATH", db_file)
    monkeypatch.setattr(fp, "SEGUNDO_MENSAJE_PATH", str(segundo_file))
    monkeypatch.setattr("informativo_raw.publisher.clima_smn.generar_bloque_clima", lambda: "")
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload, ensure_ascii=False)))

    fp.main()

    captured = capsys.readouterr()
    assert "Cooperativa recuperó puestos de trabajo" in captured.out
    assert f"HITL listo para publicar: {run['run_id']}" in captured.err
    assert segundo_file.exists()
    assert hitl.get_run(run["run_id"])["status"] == "ready_to_publish"


def test_main_hitl_rechaza_run_sin_aprobar(tmp_path, monkeypatch, capsys):
    """main() propaga ValueError si el run HITL aún no fue aprobado."""
    import io
    import sys

    from informativo_raw.hitl import HitlStore
    from informativo_raw.publisher import formatear_pasquin as fp

    db_file = str(tmp_path / "hitl.db")
    hitl = HitlStore(db_file)
    run = hitl.create_run([1])

    payload = {
        "sections": {"NACIONALES": [{"id": 1, "title": "Nota sin aprobar", "source": "ANRED"}]},
        "_hitl": {"run_id": run["run_id"]},
    }
    monkeypatch.setattr(fp, "DB_PATH", db_file)
    monkeypatch.setattr(fp, "SEGUNDO_MENSAJE_PATH", str(tmp_path / "segundo.txt"))
    monkeypatch.setattr("informativo_raw.publisher.clima_smn.generar_bloque_clima", lambda: "")
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload, ensure_ascii=False)))

    with pytest.raises(ValueError, match="aprobación HITL válida"):
        fp.main()

    assert "HITL rechazó el borrador" in capsys.readouterr().err

