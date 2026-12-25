"""Tests unitarios de construcción de secciones y resúmenes del pasquín."""

import pytest

from informativo_raw.pasquin_sections import (
    armar_sections,
    nombre_seccion,
    resumir_para_cadena,
)

SECTION_ORDER = [
    "NACIONALES",
    "PROVINCIAL_AMBA",
    "INTERNACIONALES",
    "ZONA OESTE",
    "DEPORTES",
    "VERIFICACION",
]


def test_armar_sections_groups_articles_and_preserves_general(make_article):
    a_nac = make_article(id=1, title="Congreso debate presupuesto")
    a_gen = make_article(id=2, title="Nota miscelánea")
    a_zo = make_article(id=3, title="Obras en Morón")
    mapping = {1: "NACIONALES", 2: "GENERAL", 3: "ZONA OESTE"}

    sections = armar_sections(
        [a_nac, a_gen, a_zo],
        section_order=SECTION_ORDER,
        classifier=lambda a: mapping[a["id"]],
    )

    assert list(sections.keys()) == [*SECTION_ORDER, "GENERAL"]
    assert [a["id"] for a in sections["NACIONALES"]] == [1]
    assert [a["id"] for a in sections["GENERAL"]] == [2]
    assert [a["id"] for a in sections["ZONA OESTE"]] == [3]
    assert sections["DEPORTES"] == []


def test_armar_sections_normalizes_section_overrides_and_custom_section(make_article):
    a1 = make_article(id=10, title="Nota uno")
    a2 = make_article(id=11, title="Nota dos")
    a3 = make_article(id=12, title="Nota tres")
    a4 = make_article(id=13, title="Nota cuatro")

    sections = armar_sections(
        [a1, a2, a3, a4],
        section_override={
            "10": "zona_oeste",
            "11": "provincial / amba",
            "12": "  cultura / barrial  ",
        },
        section_order=SECTION_ORDER,
        classifier=lambda _: "DEPORTES",
    )

    assert [a["id"] for a in sections["ZONA OESTE"]] == [10]
    assert [a["id"] for a in sections["PROVINCIAL_AMBA"]] == [11]
    assert [a["id"] for a in sections["CULTURA_BARRIAL"]] == [12]
    assert [a["id"] for a in sections["DEPORTES"]] == [13]


def test_resumir_para_cadena_respects_priority_and_max_four(make_article):
    sections = {
        "GENERAL": [make_article(title="Titular general que no debería aparecer primero")],
        "VERIFICACION": [make_article(title="Chequeo sobre cifras oficiales del mes")],
        "DEPORTES": [make_article(title="Selección argentina confirma lista convocada")],
        "ZONA OESTE": [make_article(title="Inauguran centro de salud en Ituzaingó")],
        "INTERNACIONALES": [make_article(title="Cumbre regional acuerda medidas climáticas")],
        "PROVINCIAL_AMBA": [make_article(title="Provincia anuncia nuevas obras hidráulicas")],
        "NACIONALES": [make_article(title="Congreso debate proyecto de presupuesto anual")],
    }

    resumen = resumir_para_cadena(sections)

    assert resumen == [
        "Congreso debate proyecto de presupuesto anual",
        "Provincia anuncia nuevas obras hidráulicas",
        "Cumbre regional acuerda medidas climáticas",
        "Inauguran centro de salud en Ituzaingó",
    ]


def test_resumir_para_cadena_splits_colon_strips_quotes_and_checks_length(make_article):
    exact_20 = "a" * 20
    exact_21 = "b" * 21
    exact_149 = "c" * 149
    exact_150 = "d" * 150

    sections = {
        "NACIONALES": [
            make_article(title=f'"{exact_20}"'),
            make_article(title=f"'{exact_21}: subtítulo ignorado'"),
            make_article(title=f'"{exact_149}"'),
            make_article(title=exact_150),
            make_article(title="  Titular con dos puntos: detalle secundario que se descarta  "),
            make_article(title="Solo dos puntos al final sin bajada:"),
        ]
    }

    resumen = resumir_para_cadena(sections)

    assert resumen == [
        exact_21,
        exact_149,
        "Titular con dos puntos",
        "Solo dos puntos al final sin bajada:",
    ]


@pytest.mark.parametrize(
    ("section", "mode", "expected"),
    [
        ("ZONA OESTE", "zona_oeste", "ZONA OESTE"),
        ("ZONA OESTE", "generic", "LOCALES"),
        ("ZONA OESTE", "modo_inexistente", "LOCALES"),
        ("CULTURA_BARRIAL", "zona_oeste", "CULTURA_BARRIAL"),
        ("CULTURA_BARRIAL", "modo_inexistente", "CULTURA_BARRIAL"),
    ],
)
def test_nombre_seccion_all_branches(section, mode, expected):
    names_map = {
        "generic": {"ZONA OESTE": "LOCALES", "NACIONALES": "NACIONALES"},
        "zona_oeste": {"ZONA OESTE": "ZONA OESTE", "NACIONALES": "NACIONALES"},
    }

    assert nombre_seccion(section, mode, names_map) == expected
