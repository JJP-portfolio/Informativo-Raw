"""Tests de serializadores JSON y texto humano para el pasquín."""

import json

from informativo_raw.pasquin_output import articulo_to_dict, output_human, output_json

SECTION_ORDER = ["NACIONALES", "ZONA OESTE", "DEPORTES"]


def _namer(section: str, mode: str) -> str:
    if mode == "generic" and section == "ZONA OESTE":
        return "LOCALES"
    return section


def test_articulo_to_dict_minimal_omits_optional_flags(make_article):
    art = make_article(
        id=42,
        title="  Titular limpio  ",
        preview="  Preview limpio  ",
        source="ANRED",
        published_at="2026-12-20",
    )

    result = articulo_to_dict(art, tier_labeler=lambda _: "")

    assert result == {
        "id": 42,
        "title": "Titular limpio",
        "preview": "Preview limpio",
        "source": "ANRED",
        "url": art["url"],
        "category": "NACIONALES",
        "published_at": "2026-12-20",
        "_section_key": "",
    }


def test_articulo_to_dict_includes_all_optional_flags_and_cluster(make_article):
    art = make_article(
        id=7,
        source="CHEQUEADO",
        _posible_ia=0.8765,
        _propaganda="sesgo_detectado",
        _desmentido={"title": "Falso rumor sobre tarifas", "verdict": "Falso", "extra": "ignorado"},
        _chequeado_ref={"title": "Chequeo oficial", "verdict": "Verdadero", "extra": "ignorado"},
        _cobertura_extra=3,
        _femicidio=True,
        _note=True,
        _merged=True,
        _cluster_size=4,
        _cluster_sources=["NA", "EFE", "ANRED", "LAVACA"],
        _cluster_ids=[7, 8, 9, 10],
        _score_editorial=12.345,
        _blindspot=True,
    )

    result = articulo_to_dict(art, tier_labeler=lambda s: f"tier:{s}")

    assert result["_posible_ia"] == 0.88
    assert result["_propaganda"] == "sesgo_detectado"
    assert result["_desmentido"] == {"title": "Falso rumor sobre tarifas", "verdict": "Falso"}
    assert result["_chequeado_ref"] == {"title": "Chequeo oficial", "verdict": "Verdadero"}
    assert result["_cobertura_extra"] == 3
    assert result["_femicidio"] is True
    assert result["_note"] is True
    assert result["_merged"] is True
    assert result["_cluster_size"] == 4
    assert result["_cluster_sources"] == ["NA", "EFE", "ANRED", "LAVACA"]
    assert result["_cluster_ids"] == [7, 8, 9, 10]
    assert result["score_editorial"] == 12.35
    assert result["blindspot"] is True
    assert result["_tier_label"] == "tier:CHEQUEADO"


def test_output_json_with_hitl_blindspots_and_metadata(capsys, make_article):
    a1 = make_article(id=1, source="ANRED", _score_editorial=15.5, _blindspot=True)
    a2 = make_article(id=2, source="UNMEDIO", _score_editorial=0.0, _blindspot=False)
    sections = {"NACIONALES": [a1], "ZONA OESTE": [a2], "DEPORTES": []}
    hitl = {"run_id": "abc123", "status": "review"}
    blindspots = [{"id": 1, "titulo": "Asamblea vecinal", "fuente_alternativa": "ANRED"}]

    output_json(
        sections,
        [a1, a2],
        raw_count=10,
        filtered_count=4,
        date_str="2026-12-20",
        section_mode="generic",
        blindspots=blindspots,
        alt_first=True,
        hitl=hitl,
        selection_profile="equilibrado",
        section_order=SECTION_ORDER,
        section_namer=_namer,
        tier_labeler=lambda s: "comunitaria" if s == "ANRED" else "",
    )

    payload = json.loads(capsys.readouterr().out)
    assert payload["date"] == "2026-12-20"
    assert payload["raw_count"] == 10
    assert payload["filtered_count"] == 4
    assert payload["total_articles"] == 2
    assert payload["section_mode"] == "generic"
    assert payload["selection_profile"] == "equilibrado"
    assert payload["alt_first"] is True
    assert payload["_hitl"] == hitl
    assert payload["_blindspots"] == blindspots
    assert list(payload["sections"].keys()) == ["NACIONALES", "LOCALES"]
    assert payload["sections"]["NACIONALES"][0]["score_editorial"] == 15.5
    assert payload["sections"]["NACIONALES"][0]["_tier_label"] == "comunitaria"
    assert payload["sections"]["LOCALES"][0]["score_editorial"] == 0.0
    assert payload["sections"]["LOCALES"][0]["blindspot"] is False


def test_output_json_omits_empty_hitl_and_blindspots(capsys, make_article):
    art = make_article(id=5)

    output_json(
        {"NACIONALES": [art]},
        [art],
        raw_count=1,
        filtered_count=1,
        date_str="2026-12-20",
        section_order=SECTION_ORDER,
        section_namer=_namer,
        tier_labeler=lambda _: "",
    )

    payload = json.loads(capsys.readouterr().out)
    assert "_hitl" not in payload
    assert "_blindspots" not in payload


def test_output_human_markers_truncation_blindspots_and_footer(capsys, make_article):
    long_title = "T" * 115
    exact_100 = "E" * 100
    a1 = make_article(
        id=101,
        source="CLARIN",
        title=long_title,
        _propaganda=True,
        _posible_ia=0.9,
        _desmentido={"title": "x", "verdict": "Falso"},
        _chequeado_ref={"title": "y", "verdict": "Engañoso"},
        _merged=True,
        _cluster_size=7,
        _cluster_sources=["NA", "EFE", "AP", "ANRED", "LAVACA", "FARCO", "TIEMPOAR"],
    )
    a2 = make_article(
        id=102,
        source="UNMEDIO",
        title=exact_100,
        _merged=True,
        _cluster_size=5,
        _cluster_sources=["S1", "S2", "S3", "S4", "S5"],
    )
    a3 = make_article(
        id=103,
        source="FARCO",
        title="Sin cluster múltiple",
        _merged=True,
        _cluster_size=1,
        _cluster_sources=["FARCO"],
    )
    blindspots = [
        {"titulo": f"Tema blindspot {i} " + ("x" * 100), "fuente_alternativa": f"ALT{i}"}
        for i in range(1, 8)
    ]

    output_human(
        {"NACIONALES": [a1], "ZONA OESTE": [a2, a3], "DEPORTES": []},
        [a1, a2, a3],
        raw_count=20,
        filtered_count=8,
        date_str="2026-12-20",
        section_mode="generic",
        blindspots=blindspots,
        section_order=SECTION_ORDER,
        section_namer=_namer,
    )

    out = capsys.readouterr().out
    assert "Fecha: 2026-12-20" in out
    assert "Artículos: 3 (20 brutos, 8 filtrados)" in out
    assert f"{'T' * 97}..." in out
    assert exact_100 in out
    assert "⚠️ 🤖 ❌ ✅ 🔗(7): NA, EFE, AP, ANRED, LAVACA…(+2)" in out
    assert "🔗(5): S1, S2, S3, S4, S5" in out
    assert "🔗(1)" not in out
    assert "BLINDSPOTS — 7 temas que mainstream no cubre" in out
    assert "Fuente: ALT1" in out
    assert "Fuente: ALT5" in out
    assert "Fuente: ALT6" not in out
    assert "… y 2 más" in out
    assert "IDs por sección:" in out
    assert "  NACIONALES: 101" in out
    assert "  LOCALES: 102, 103" in out
