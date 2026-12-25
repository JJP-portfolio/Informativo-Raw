"""Tests unitarios para informativo_raw.publisher.clima_smn."""

import io
import json
import sys
import urllib.error
from unittest.mock import MagicMock

import pytest

import informativo_raw.publisher.clima_smn as clima_smn
from informativo_raw.publisher.clima_smn import (
    REGIONES,
    Estacion,
    _buscar_ciudad,
    _fetch_wttr_fallback,
    _parse_stations,
    _temperatura_str,
    _traducir_desc,
    _traducir_wttr_desc,
    generar_bloque_clima,
    main,
)


class TestParseStations:
    def test_estacion_completa_con_wind_deg(self):
        raw = [
            {
                "name": "Salta",
                "province": "Salta",
                "weather": {
                    "temp": 24.5,
                    "description": "Partly cloudy",
                    "humidity": 55,
                    "wind_speed": 14,
                    "wind_deg": "NE",
                },
            }
        ]
        res = _parse_stations(raw)
        assert res == [
            Estacion(
                name="Salta",
                province="Salta",
                temp=24.5,
                description="Partly cloudy",
                humidity=55,
                wind_speed=14,
                wind_deg="NE",
            )
        ]

    def test_campos_faltantes_y_weather_none(self):
        raw = [
            {"name": "Posadas"},
            {"name": "Ushuaia", "province": "Tierra del Fuego", "weather": None},
            {},
        ]
        res = _parse_stations(raw)
        assert res == [
            Estacion(name="Posadas", province=""),
            Estacion(name="Ushuaia", province="Tierra del Fuego"),
            Estacion(name="", province=""),
        ]

    def test_lista_vacia(self):
        assert _parse_stations([]) == []


class TestTemperaturaStr:
    @pytest.mark.parametrize(
        ("temp", "esperado"),
        [
            (None, "--°C"),
            (0, "0°C"),
            (0.0, "0°C"),
            (25, "25°C"),
            (25.0, "25°C"),
            (21.6, "21.6°C"),
            (-3.4, "-3.4°C"),
        ],
    )
    def test_formateo_temperatura(self, temp, esperado):
        assert _temperatura_str(temp) == esperado


class TestBuscarCiudad:
    def test_match_exacto_provincia_y_ciudad(self):
        estaciones = [
            Estacion(name="San Luis", province="Otra Provincia", temp=10),
            Estacion(name="san luis", province="San Luis", temp=22),
        ]
        res = _buscar_ciudad(estaciones, "San Luis", "San Luis")
        assert res == estaciones[1]

    def test_fallback_solo_ciudad(self):
        estaciones = [
            Estacion(name="Mendoza", province="Mendoza Aeropuerto", temp=28),
        ]
        res = _buscar_ciudad(estaciones, "Mendoza", "mendoza")
        assert res == estaciones[0]

    def test_fallback_prefijo_cinco_caracteres(self):
        estaciones = [
            Estacion(name="Posadas Aero", province="Otra", temp=31),
        ]
        res = _buscar_ciudad(estaciones, "Misiones", "Posadas")
        assert res == estaciones[0]

    def test_miss_retorna_none(self):
        estaciones = [Estacion(name="Salta", province="Salta", temp=25)]
        assert _buscar_ciudad(estaciones, "Chubut", "Comodoro Rivadavia") is None


class TestTraducirDesc:
    @pytest.mark.parametrize(
        ("entrada", "esperado"),
        [
            ("", "--"),
            ("Clear", "Despejado"),
            ("  Partly cloudy  ", "Parcialmente nublado"),
            ("Light rain", "Lluvia ligera"),
            ("Patchy light rain with thun", "Lluvia ligera con tormenta"),
            ("Thundery outbreaks trunc", "Posibilidad de tormentas"),
            ("Patchy rain nearby extra", "Lluvia ligera irregular"),
            ("Light rain shower extra", "Lluvia ligera"),
            ("Moderate rain extra", "Lluvia moderada"),
            ("Torrential downpour", "Lluvia intensa"),
            ("Freezing drizzle extra", "Llovizna ligera"),
            ("Blowing snow extra", "Nieve"),
            ("Mixed sleet", "Aguanieve"),
            ("Mostly partly cloudy skies", "Parcialmente nublado"),
            ("Very cloudy afternoon", "Nublado"),
            ("Overcast skies", "Cubierto"),
            ("Mostly sunny", "Despejado"),
            ("Dense fog bank", "Neblina"),
            ("Condición rara", "Condición rara"),
        ],
    )
    def test_traducir_wttr_desc(self, entrada, esperado):
        assert _traducir_wttr_desc(entrada) == esperado

    @pytest.mark.parametrize(
        ("entrada", "esperado"),
        [
            ("", "--"),
            ("Sunny", "Soleado"),
            ("Moderate rain", "Lluvia moderada"),
            ("Clima inusual", "Clima inusual"),
        ],
    )
    def test_traducir_desc(self, entrada, esperado):
        assert _traducir_desc(entrada) == esperado


class TestGenerarBloqueClima:
    def test_lista_vacia_retorna_vacio(self):
        assert generar_bloque_clima([]) == ""

    def test_estaciones_en_memoria_y_ciudades_faltantes(self):
        estaciones = [
            Estacion(name="Salta", province="Salta", temp=25.0, description="Clear"),
            Estacion(
                name="Capital Federal",
                province="Capital Federal",
                temp=22.4,
                description="Partly cloudy",
            ),
            Estacion(name="Ushuaia", province="Tierra del Fuego", temp=None, description=""),
        ]
        bloque = generar_bloque_clima(estaciones)
        assert bloque.startswith("🌤️ CLIMA NACIONAL\n")
        assert bloque.endswith("\n")
        assert "NOA: Salta 25°C (Despejado) — San Salvador de Jujuy -- — San Miguel de Tucumán --" in bloque
        assert "Centro: Córdoba -- — Rosario -- — Capital Federal 22.4°C (Parcialmente nublado)" in bloque
        assert "Ushuaia --°C (--)" in bloque
        for region in REGIONES:
            assert f"{region['emoji']} {region['nombre']}:" in bloque

    def test_descripcion_mayor_a_35_chars_truncada(self):
        desc_larga = "Condición meteorológica excepcionalmente extensa"
        estaciones = [
            Estacion(name="Salta", province="Salta", temp=19, description=desc_larga),
        ]
        bloque = generar_bloque_clima(estaciones)
        assert f"Salta 19°C ({desc_larga[:35]})" in bloque
        assert desc_larga not in bloque

    def test_fetch_error_retorna_vacio(self, monkeypatch):
        def _fail():
            raise RuntimeError("SMN caído")

        monkeypatch.setattr(clima_smn, "_fetch_weather_data", _fail)
        assert generar_bloque_clima() == ""


class TestFetchWttrFallback:
    def test_json_valido(self, monkeypatch):
        urls_llamadas: list[str] = []
        payload = json.dumps(
            {
                "current_condition": [
                    {
                        "temp_C": "23",
                        "weatherDesc": [{"value": "Partly cloudy"}],
                        "humidity": "60",
                        "windspeedKmph": "12",
                        "winddir16Point": "SSO",
                    }
                ]
            }
        ).encode("utf-8")

        class _FakeResp:
            def __enter__(self):
                return io.BytesIO(payload)

            def __exit__(self, *args):
                return False

        def _fake_urlopen(req, timeout=10):
            urls_llamadas.append(req.full_url)
            return _FakeResp()

        monkeypatch.setattr(clima_smn.urllib.request, "urlopen", _fake_urlopen)

        res = _fetch_wttr_fallback()
        assert len(res) == 16
        assert len(urls_llamadas) == 16
        assert all("wttr.in/" in u and "format=j1" in u for u in urls_llamadas)
        primera = res[0]
        assert primera["name"] == "Capital Federal"
        assert primera["weather"] == {
            "temp": 23.0,
            "description": "Parcialmente nublado",
            "humidity": 60,
            "wind_speed": 12,
            "wind_deg": "SSO",
        }

    def test_error_no_propaga(self, monkeypatch):
        def _fail_urlopen(req, timeout=10):
            raise urllib.error.URLError("sin red")

        monkeypatch.setattr(clima_smn.urllib.request, "urlopen", _fail_urlopen)

        assert _fetch_wttr_fallback() == []

    def test_error_parcial_continua_con_resto(self, monkeypatch):
        payload = json.dumps(
            {
                "current_condition": [
                    {
                        "temp_C": "18",
                        "weatherDesc": [{"value": "Clear"}],
                        "humidity": "40",
                        "windspeedKmph": "8",
                        "winddir16Point": "N",
                    }
                ]
            }
        ).encode("utf-8")
        llamadas = {"n": 0}

        def _flaky_urlopen(req, timeout=10):
            llamadas["n"] += 1
            if llamadas["n"] == 1:
                raise urllib.error.URLError("timeout")
            resp = MagicMock()
            resp.__enter__.return_value = io.BytesIO(payload)
            resp.__exit__.return_value = False
            return resp

        monkeypatch.setattr(clima_smn.urllib.request, "urlopen", _flaky_urlopen)

        res = _fetch_wttr_fallback()
        assert len(res) == 15
        assert res[0]["name"] == "Salta"


class TestMain:
    def test_main_texto_formateado(self, monkeypatch, capsys):
        raw = [
            {
                "name": "Salta",
                "province": "Salta",
                "weather": {
                    "temp": 27,
                    "description": "Sunny",
                    "humidity": 35,
                    "wind_speed": 10,
                    "wind_deg": "E",
                },
            }
        ]
        monkeypatch.setattr(clima_smn, "_fetch_weather_data", lambda: raw)
        monkeypatch.setattr(sys, "argv", ["clima_smn.py"])

        main()

        captured = capsys.readouterr()
        assert "🌤️ CLIMA NACIONAL" in captured.out
        assert "Salta 27°C (Soleado)" in captured.out
        assert captured.err == ""

    def test_main_json(self, monkeypatch, capsys):
        raw = [
            {
                "name": "Rosario",
                "province": "Santa Fe",
                "weather": {
                    "temp": 20.5,
                    "description": "Despejado",
                    "humidity": 50,
                    "wind_speed": 15,
                    "wind_deg": "SE",
                },
            }
        ]
        monkeypatch.setattr(clima_smn, "_fetch_weather_data", lambda: raw)
        monkeypatch.setattr(sys, "argv", ["clima_smn.py", "--json"])

        main()

        captured = capsys.readouterr()
        parsed = json.loads(captured.out)
        assert parsed == [
            {
                "name": "Rosario",
                "province": "Santa Fe",
                "temp": 20.5,
                "description": "Despejado",
                "humidity": 50,
                "wind_speed": 15,
                "wind_deg": "SE",
            }
        ]

    def test_main_error_fetch_sale_con_codigo_1(self, monkeypatch, capsys):
        def _fail():
            raise RuntimeError("fallo total")

        monkeypatch.setattr(clima_smn, "_fetch_weather_data", _fail)
        monkeypatch.setattr(sys, "argv", ["clima_smn.py"])

        with pytest.raises(SystemExit) as exc:
            main()

        assert exc.value.code == 1
        assert "fallo total" in capsys.readouterr().err
