"""Tests unitarios para informativo_raw.publisher.formatear_whatsapp."""

import io
import json
import sys
from datetime import datetime

import informativo_raw.publisher.clima_smn as clima_smn
import informativo_raw.publisher.formatear_whatsapp as fw


def _freeze_dt(monkeypatch, dt: datetime) -> None:
    class _FrozenDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return dt

    monkeypatch.setattr(fw, "datetime", _FrozenDatetime)


def _sample_data() -> dict:
    return {
        "date": "2026-12-20",
        "sections": {
            "NACIONALES": [
                {
                    "title": "Trabajadores recuperaron una planta industrial en Quilmes",
                    "preview": (
                        "La cooperativa textil retomó la producción con 120 familias "
                        "en la planta de Quilmes. El acuerdo garantiza la continuidad laboral."
                    ),
                    "source": "ANRED",
                }
            ],
            "ZONA OESTE": [
                {
                    "title": "Asamblea vecinal por frecuencias de colectivos en Morón",
                    "preview": (
                        "Usuarios del transporte público presentaron un petitorio ante "
                        "el municipio para recuperar servicios nocturnos en el distrito."
                    ),
                    "source": "UNMEDIO, FMENTRANSITO",
                }
            ],
        },
    }


class TestParticionarMensajes:
    def test_texto_corto_en_una_parte(self):
        texto = "Línea uno\nLínea dos"
        assert fw._particionar_mensajes(texto, 100) == [texto]

    def test_texto_vacio_retorna_lista_vacia(self):
        assert fw._particionar_mensajes("   \n\n  ", 50) == []

    def test_texto_largo_corta_en_newline(self):
        texto = "\n".join([f"Bloque número {i:02d} con contenido" for i in range(6)])
        max_chars = 65
        partes = fw._particionar_mensajes(texto, max_chars)
        assert len(partes) >= 3
        assert all(len(p) <= max_chars for p in partes)
        assert "\n".join(partes) == texto

    def test_linea_unica_mayor_al_limite_hace_split_duro(self):
        linea = "X" * 25
        partes = fw._particionar_mensajes(linea, 10)
        assert partes == ["XXXXXXXXXX", "XXXXXXXXXX", "XXXXX"]


class TestFormatearTextoCompleto:
    def test_render_con_fecha_fija_y_secciones(self, monkeypatch, fixed_now):
        _freeze_dt(monkeypatch, fixed_now)
        data = _sample_data()

        salida = fw.formatear_texto_completo(data)

        assert "INFORMATIVORAW — domingo 20/12/2026" in salida
        assert "📢 CADENA:" in salida
        assert "🇦🇷 NACIONALES" in salida
        assert "TRABAJADORES RECUPERARON UNA PLANTA INDUSTRIAL EN QUILMES" in salida
        assert "📍 ZONA OESTE" in salida
        assert "ASAMBLEA VECINAL POR FRECUENCIAS DE COLECTIVOS EN MORÓN" in salida

    def test_fallback_truncar_para_preview_sin_punto_final(self, monkeypatch, fixed_now):
        _freeze_dt(monkeypatch, fixed_now)
        data = {
            "sections": {
                "NACIONALES": [
                    {
                        "title": "Nota sin punto final en copete",
                        "preview": "Texto largo sin signo de cierre " * 45,
                        "source": "NA",
                    }
                ]
            }
        }

        salida = fw.formatear_texto_completo(data)
        assert "..." in salida


class TestSegundoMensajeWhatsapp:
    def test_incluye_edicion_clima_fuentes_y_cierre(self, monkeypatch):
        monkeypatch.setattr(
            clima_smn,
            "generar_bloque_clima",
            lambda: "🌤️ CLIMA NACIONAL\nNOA: Salta 25°C (Despejado)\n",
        )

        segundo = fw._generar_segundo_mensaje_whatsapp(_sample_data())

        assert "📰 EDICIÓN: 2026-12-20" in segundo
        assert "🌤️ CLIMA NACIONAL" in segundo
        assert "Salta 25°C (Despejado)" in segundo
        assert "• ANRED\n• FMENTRANSITO\n• UNMEDIO" in segundo
        assert fw.CANAL_LINK in segundo
        assert fw.WHATSAPP_LINK in segundo
        assert fw.MP_ALIAS in segundo

    def test_fallo_clima_no_bloquea_segundo_mensaje(self, monkeypatch):
        def _boom():
            raise RuntimeError("SMN sin respuesta")

        monkeypatch.setattr(clima_smn, "generar_bloque_clima", _boom)

        segundo = fw._generar_segundo_mensaje_whatsapp(_sample_data())

        assert "CLIMA NACIONAL" not in segundo
        assert "📎 FUENTES" in segundo
        assert fw.CANAL_LINK in segundo

    def test_cierre_custom_se_devuelve_directo(self, monkeypatch):
        monkeypatch.setattr(
            clima_smn,
            "generar_bloque_clima",
            lambda: "NO DEBE APARECER",
        )
        data = {"_cierre": "  Cierre editorial personalizado  ", "sections": {}}

        assert fw._generar_segundo_mensaje_whatsapp(data) == "Cierre editorial personalizado"


class TestMain:
    def test_main_multipart_desde_json_en_tmp_path(self, tmp_path, monkeypatch, capsys, fixed_now):
        _freeze_dt(monkeypatch, fixed_now)
        monkeypatch.setattr(
            clima_smn,
            "generar_bloque_clima",
            lambda: "🌤️ CLIMA NACIONAL\nCentro: Rosario 23°C (Soleado)\n",
        )
        json_path = tmp_path / "pasquin_data.json"
        json_path.write_text(json.dumps(_sample_data(), ensure_ascii=False), encoding="utf-8")
        monkeypatch.setattr(sys, "stdin", io.StringIO(json_path.read_text(encoding="utf-8")))

        fw.main()

        captured = capsys.readouterr()
        assert captured.out.startswith("(1/2)\n")
        assert "\n(2/2)\n" in captured.out
        assert "INFORMATIVORAW — domingo 20/12/2026" in captured.out
        assert "Rosario 23°C (Soleado)" in captured.out
        assert "WhatsApp: 2 mensaje(s)," in captured.err
        assert "(1/2):" in captured.err
        assert "(2/2):" in captured.err

    def test_main_multipart_con_limite_chico(self, tmp_path, monkeypatch, capsys, fixed_now):
        _freeze_dt(monkeypatch, fixed_now)
        monkeypatch.setattr(fw, "WHATSAPP_MAX", 120)
        monkeypatch.setattr(clima_smn, "generar_bloque_clima", lambda: "")
        json_path = tmp_path / "pasquin_largo.json"
        json_path.write_text(json.dumps(_sample_data(), ensure_ascii=False), encoding="utf-8")
        monkeypatch.setattr(sys, "stdin", io.StringIO(json_path.read_text(encoding="utf-8")))

        fw.main()

        captured = capsys.readouterr()
        assert captured.out.startswith("(1/")
        assert "WhatsApp: " in captured.err
        assert "(1/" in captured.err

    def test_main_salida_simple_sin_prefijo_paginado(self, tmp_path, monkeypatch, capsys, fixed_now):
        _freeze_dt(monkeypatch, fixed_now)
        monkeypatch.setattr(fw, "_generar_segundo_mensaje_whatsapp", lambda _data: "")
        json_path = tmp_path / "pasquin_simple.json"
        json_path.write_text(json.dumps(_sample_data(), ensure_ascii=False), encoding="utf-8")
        monkeypatch.setattr(sys, "stdin", io.StringIO(json_path.read_text(encoding="utf-8")))

        fw.main()

        captured = capsys.readouterr()
        assert not captured.out.startswith("(1/")
        assert "INFORMATIVORAW — domingo 20/12/2026" in captured.out
        assert "WhatsApp: 1 mensaje(s)," in captured.err
