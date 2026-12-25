import pytest

from informativo_raw.config import SOURCES
from informativo_raw.source_policy import (
    SOURCE_CONFIDENCE,
    TIER_COMUNITARIAS,
    TIER_MAINSTREAM,
    TIER_ZO,
    get_source_confidence,
)
import informativo_raw.sources  # noqa: F401 — asegura registro completo
from informativo_raw.sources.base import _source_registry, get_source_class
from informativo_raw.sources.html_scraper import HtmlScraperSource
from informativo_raw.sources.rss_generic import RssGenericSource
from informativo_raw.sources.tiempoar import TiempoArSource


def test_lagaceta_is_configured_as_active_rss_source():
    config = SOURCES["LAGACETA"]

    assert config["status"] == "active"
    assert config["rss_url"] == "https://feeds.feedburner.com/LaGacetaOnline"
    assert get_source_class("LAGACETA").__name__ == "RssGenericSource"


def test_lagaceta_belongs_to_mainstream_with_explicit_confidence():
    assert "LAGACETA" in TIER_MAINSTREAM
    assert get_source_confidence("LAGACETA") == 6


@pytest.mark.parametrize(
    ("source_key", "expected_confidence"),
    [
        ("TIEMPOAR", 7),
        ("FARCO", 7),
        ("CANALABIERTO", 7),
        ("LATINTA", 7),
        ("ELGRITODELSUR", 6),
        ("ENFANTTERRIBLE", 6),
        ("RADIOGRAFICA", 7),
    ],
)
def test_comunitarias_reclassified_and_new_sources(source_key, expected_confidence):
    assert source_key in TIER_COMUNITARIAS
    assert source_key not in TIER_MAINSTREAM
    assert source_key in SOURCE_CONFIDENCE
    assert SOURCE_CONFIDENCE[source_key] == expected_confidence
    assert source_key in _source_registry
    assert SOURCES[source_key]["status"] == "active"
    assert SOURCES[source_key]["type"] == "comunitario"


@pytest.mark.parametrize(
    ("source_key", "expected_confidence"),
    [
        ("ELCACTUS", 6),
        ("EL1DIGITAL", 6),
        ("NOFICCIONWEB", 6),
        ("LACIUDAD", 5),
    ],
)
def test_zona_oeste_sources_in_tier_zo_and_registry(source_key, expected_confidence):
    assert source_key in TIER_ZO
    assert source_key in SOURCE_CONFIDENCE
    assert SOURCE_CONFIDENCE[source_key] == expected_confidence
    assert source_key in _source_registry
    assert SOURCES[source_key]["status"] == "active"
    assert SOURCES[source_key]["type"] == "zonawest"


@pytest.mark.parametrize("source_key", ["FMENTRANSITO", "LACIUDAD"])
def test_migrated_rss_sources_resolve_to_rss_generic(source_key):
    assert _source_registry[source_key] is RssGenericSource
    assert get_source_class(source_key) is RssGenericSource
    assert SOURCES[source_key]["rss_url"].startswith("https://")
    assert "custom_scraper" not in SOURCES[source_key]


def test_tiempoar_resolves_to_tiempoar_source():
    assert _source_registry["TIEMPOAR"] is TiempoArSource
    assert get_source_class("TIEMPOAR") is TiempoArSource
    assert get_source_class("TIEMPOAR") is not HtmlScraperSource
    cfg = SOURCES["TIEMPOAR"]
    assert cfg["wp_api_url"].startswith("https://")
    assert "wp-json/wp/v2/" in cfg["wp_api_url"]
    for key in ("title_selector", "link_selector"):
        assert isinstance(cfg[key], str)
        assert bool(cfg[key].strip())
    assert "preview_selector" in cfg
    assert isinstance(cfg["preview_selector"], str)


def test_repaired_html_and_wrapping_sources_configs():
    for key in ("article_selector", "title_selector", "link_selector", "preview_selector"):
        sel = SOURCES["MUNDOGREMIAL"][key]
        assert isinstance(sel, str)
        assert bool(sel.strip())
    andigital_wrapper = SOURCES["ANDIGITAL"]["wrapper_selector"]
    assert isinstance(andigital_wrapper, str)
    assert bool(andigital_wrapper.strip())
    infonews = SOURCES["INFONEWS"]
    for key in ("article_selector", "time_selector"):
        assert isinstance(infonews[key], str)
        assert bool(infonews[key].strip())
    assert "preview_selector" in infonews
    assert isinstance(infonews["preview_selector"], str)


@pytest.mark.parametrize("source_key", ["DIPUTADOS_NOV", "DIPUTADOS_DIP"])
def test_diputados_resolves_to_html_scraper_without_rss(source_key):
    assert get_source_class(source_key) is HtmlScraperSource
    assert "article_selector" in SOURCES[source_key]
    assert "rss_url" not in SOURCES[source_key]


def test_dead_source_stubs_not_registered():
    assert "AFP" not in _source_registry
    assert "DPA" not in _source_registry


def test_no_duplicate_register_source_keys():
    import ast
    from pathlib import Path

    sources_dir = Path(__file__).resolve().parents[1] / "src" / "informativo_raw" / "sources"
    seen: dict[str, str] = {}
    duplicates: list[tuple[str, str, str]] = []

    for py_file in sorted(sources_dir.glob("*.py")):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.ClassDef):
                continue
            for dec in node.decorator_list:
                if isinstance(dec, ast.Call) and getattr(dec.func, "id", "") == "register_source":
                    arg = ast.literal_eval(dec.args[0])
                    keys = [arg] if isinstance(arg, str) else list(arg)
                    for key in keys:
                        if key in seen:
                            duplicates.append((key, seen[key], py_file.name))
                        seen[key] = py_file.name

    assert duplicates == []


def test_toda_fuente_activa_en_exactamente_un_tier_o_solo_archivo():
    """Invariante: toda fuente activa pertenece a un único TIER_* o FUENTES_SOLO_ARCHIVO."""
    from informativo_raw.source_policy import (
        FUENTES_SOLO_ARCHIVO,
        TIER_CABLES,
        TIER_FACTCHECK,
        TIER_INFOBAE,
        TIER_SECUNDARIAS,
    )

    buckets = {
        "TIER_CABLES": TIER_CABLES,
        "TIER_FACTCHECK": TIER_FACTCHECK,
        "TIER_COMUNITARIAS": TIER_COMUNITARIAS,
        "TIER_ZO": TIER_ZO,
        "TIER_MAINSTREAM": TIER_MAINSTREAM,
        "TIER_INFOBAE": TIER_INFOBAE,
        "TIER_SECUNDARIAS": TIER_SECUNDARIAS,
        "FUENTES_SOLO_ARCHIVO": FUENTES_SOLO_ARCHIVO,
    }

    activas = [k for k, v in sorted(SOURCES.items()) if v.get("status") == "active"]
    huerfanas = []
    duplicadas = []
    sin_clase = []

    for source_key in activas:
        hits = [name for name, members in buckets.items() if source_key in members]
        if not hits:
            huerfanas.append(source_key)
        elif len(hits) > 1:
            duplicadas.append((source_key, hits))
        if get_source_class(source_key) is None:
            sin_clase.append(source_key)

    assert huerfanas == [], f"Fuentes activas sin tier ni FUENTES_SOLO_ARCHIVO: {huerfanas}"
    assert duplicadas == [], f"Fuentes activas duplicadas en múltiples buckets: {duplicadas}"
    assert sin_clase == [], f"Fuentes activas sin clase registrada: {sin_clase}"

