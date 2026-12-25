"""Tests para classifier/geo.py — clasificación geográfica."""

import sys
import os

from informativo_raw.classifier.geo import classify_geo


def test_geo_localidad_moron():
    """Reconoce 'Morón' en el título como localidad/partido."""
    result = classify_geo("Obras en Morón", "", "UNMEDIO")
    assert result["nivel"] in ("localidad", "partido")
    assert result.get("partido") == "Morón"
    assert result.get("provincia") == "Buenos Aires"

def test_geo_partido_merlo():
    """Reconoce 'Merlo' como partido."""
    result = classify_geo("Noticias de Merlo", "", "OESTENOTI")
    assert result.get("partido") == "Merlo"

def test_geo_provincia_cordoba():
    """Reconoce 'Córdoba' como provincia."""
    result = classify_geo("Incendios en Córdoba", "", "CLARIN")
    assert result.get("provincia") == "Córdoba"
    assert result.get("iso_provincia") == "AR-X"

def test_geo_fallback_source():
    """Cae al geo por fuente cuando no hay coincidencia en texto."""
    result = classify_geo("Alguna noticia", "", "UNMEDIO")
    assert result.get("partido") == "Morón"
    assert result.get("nivel") == "partido"

def test_geo_mundo():
    """Sin menciones argentinas, fuente NA → nivel pais."""
    result = classify_geo("International news", "", "AP")
    assert result["nivel"] == "mundo"

def test_geo_provincia_mendoza():
    """Provincias de una sola palabra matchean correctamente."""
    result = classify_geo("Vitivinicultura en Mendoza", "", "NA")
    assert result.get("provincia") == "Mendoza"
    assert result.get("iso_provincia") == "AR-M"


# ── Fallback sin spaCy: frases multi-palabra y cacheo de centinela ──────────

def test_geo_fallback_partido_la_matanza(monkeypatch):
    import informativo_raw.classifier.geo as geo_mod

    monkeypatch.setattr(geo_mod, "_get_nlp", lambda: None)
    result = classify_geo("Reclamo vecinal en La Matanza", "", "NA")
    assert result["nivel"] == "partido"
    assert result.get("partido") == "La Matanza"
    assert result.get("provincia") == "Buenos Aires"
    assert result.get("iso_provincia") == "AR-B"


def test_geo_fallback_localidad_multipalabra_san_antonio_de_padua(monkeypatch):
    import informativo_raw.classifier.geo as geo_mod

    monkeypatch.setattr(geo_mod, "_get_nlp", lambda: None)
    result = classify_geo("Cortes de luz en San Antonio de Padua", "", "NA")
    assert result["nivel"] == "localidad"
    assert result.get("localidad") == "San Antonio de Padua"
    assert result.get("partido") == "Merlo"
    assert result.get("provincia") == "Buenos Aires"


def test_geo_fallback_localidad_ramos_mejia_con_gazetteer(monkeypatch):
    """Valida matching de 'Ramos Mejía' (nota: falta en geo_data.py, fuera de alcance)."""
    import informativo_raw.classifier.geo as geo_mod
    from informativo_raw.classifier.geo_data import GEO_AR

    monkeypatch.setattr(geo_mod, "_get_nlp", lambda: None)
    monkeypatch.setitem(GEO_AR["localidades"], "Ramos Mejía", {"partido": "La Matanza"})
    geo_mod._LOOKUP_CACHE = None

    result = classify_geo("Obras sobre la avenida en Ramos Mejía", "", "NA")
    assert result["nivel"] == "localidad"
    assert result.get("localidad") == "Ramos Mejía"
    assert result.get("partido") == "La Matanza"
    assert result.get("provincia") == "Buenos Aires"


def test_geo_fallback_santa_fe(monkeypatch):
    import informativo_raw.classifier.geo as geo_mod

    monkeypatch.setattr(geo_mod, "_get_nlp", lambda: None)
    result = classify_geo("Inundación en Santa Fe", "", "NA")
    assert result.get("provincia") == "Santa Fe"
    assert result.get("iso_provincia") == "AR-S"


def test_geo_fallback_mar_del_plata(monkeypatch):
    import informativo_raw.classifier.geo as geo_mod

    monkeypatch.setattr(geo_mod, "_get_nlp", lambda: None)
    result = classify_geo("Temporada turística en Mar del Plata", "", "NA")
    assert result["nivel"] == "partido"
    assert result.get("partido") == "Mar del Plata / General Pueyrredón"
    assert result.get("provincia") == "Buenos Aires"
    assert result.get("iso_provincia") == "AR-B"


def test_geo_fallback_sin_menciones(monkeypatch):
    import informativo_raw.classifier.geo as geo_mod

    monkeypatch.setattr(geo_mod, "_get_nlp", lambda: None)
    result = classify_geo("Global summit on renewable energy", "", "AP")
    assert result["nivel"] == "mundo"
    assert "localidad" not in result
    assert "partido" not in result
    assert "provincia" not in result


def test_get_nlp_cachea_centinela_si_spacy_no_esta(monkeypatch):
    import builtins
    import informativo_raw.classifier.geo as geo_mod

    intentos = {"n": 0}
    orig_import = builtins.__import__

    def _fake_import(name, *args, **kwargs):
        if name == "spacy":
            intentos["n"] += 1
            raise ImportError("No module named 'spacy'")
        return orig_import(name, *args, **kwargs)

    saved_nlp = geo_mod._nlp
    try:
        geo_mod._nlp = None
        monkeypatch.setattr(builtins, "__import__", _fake_import)
        assert geo_mod._get_nlp() is None
        assert geo_mod._get_nlp() is None
        assert intentos["n"] == 1
    finally:
        geo_mod._nlp = saved_nlp
