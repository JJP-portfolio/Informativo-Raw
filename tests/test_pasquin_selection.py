"""Tests de selección editorial y diversificación de artículos del pasquín."""

from contextlib import closing
from datetime import datetime

import pytest

from informativo_raw import pasquin_selection


class _FrozenDateTime(datetime):
    """Subclase mínima de datetime con now() determinista."""

    _frozen = datetime(2026, 12, 20, 12, 0, 0)

    @classmethod
    def now(cls, tz=None):
        if tz is None:
            return cls._frozen
        return cls._frozen.replace(tzinfo=tz)


def _patch_clock_and_db(monkeypatch, temp_store, frozen_dt: datetime):
    class _Now(_FrozenDateTime):
        _frozen = frozen_dt

    monkeypatch.setattr(pasquin_selection, "datetime", _Now)
    monkeypatch.setattr(pasquin_selection, "DB_PATH", temp_store.db_path)


def _insert_article_with_scraped_at(temp_store, make_article, scraped_at: str, **overrides) -> int:
    import sqlite3

    art = make_article(**overrides)
    assert temp_store.save_article(art) is True
    with closing(sqlite3.connect(temp_store.db_path)) as conn, conn:
        conn.execute(
            "UPDATE articles SET scraped_at = ? WHERE url = ?",
            (scraped_at, art["url"]),
        )
        row_id = conn.execute(
            "SELECT id FROM articles WHERE url = ?",
            (art["url"],),
        ).fetchone()[0]
        conn.commit()
    return row_id


def _seed_diverse_pool(temp_store, make_article, scraped_at: str) -> dict[str, list[int]]:
    """Inserta artículos variados en todos los buckets usados por fetch_latest_articles."""
    buckets = {
        "comunitarias_ar": [
            ("ANRED", "Asamblea barrial reclama mejoras en transporte"),
            ("LAVACA", "Cooperativa textil abre nueva planta recuperada"),
            ("FARCO", "Radios comunitarias debaten ley de medios"),
            ("TIEMPOAR", "Paritaria docente define medidas de fuerza"),
            ("INFONEWS", "Organizaciones convocan jornada por vivienda"),
            ("ANSOL", "Federación mutual impulsa créditos productivos"),
        ],
        "sur_global": [
            ("IPS_NOTICIAS", "Cumbre agrícola analiza sequía en Sudamérica"),
            ("PRENSALATINA", "Bloque regional acuerda corredor ferroviario"),
            ("NODAL", "Foro universitario discute integración energética"),
            ("RESUMENLAT", "Sindicatos portuarios coordinan reclamo regional"),
        ],
        "zo_strict": [
            ("UNMEDIO", "Municipio de Morón amplía centro de salud"),
            ("ELCACTUS", "Vecinos de Castelar reclaman poda y luminarias"),
            ("EL1DIGITAL", "Universidad de La Matanza abre tecnicaturas"),
            ("NOFICCIONWEB", "Estación Haedo suma frecuencias nocturnas"),
        ],
        "zo_other": [
            ("ANDIGITAL", "Obras viales avanzan sobre el corredor bonaerense"),
        ],
        "factcheck": [
            ("CHEQUEADO", "Verifican cifras oficiales sobre inflación mensual"),
        ],
        "cables_es": [
            ("NA", "Senado debate presupuesto nacional en comisión"),
            ("EFE", "Banco Central publica informe trimestral de reservas"),
            ("AP", "Acuerdo comercial modifica aranceles agrícolas"),
            ("BBCMUNDO", "Informe global alerta sobre olas de calor"),
            ("FRANCE24", "Parlamento europeo vota directiva climática"),
        ],
        "cables_en": [
            ("GUARDIAN", "European grid expands offshore wind capacity"),
            ("DW", "Rail operators test hydrogen passenger trains"),
            ("ALJAZEERA", "Shipping routes adjust amid canal congestion"),
            ("KYODO", "Ports adopt automated container tracking tools"),
        ],
        "mainstream": [
            ("CLARIN", "Empresarios esperan definiciones tributarias"),
            ("PAGINA12", "Gremios industriales evalúan impacto tarifario"),
            ("LANACION", "Exportadores proyectan cosecha récord este año"),
            ("INFOBAE", "Mercados siguen negociación de deuda externa"),
            ("AMBITO", "Tasas de interés mantienen estabilidad semanal"),
        ],
        "secundarias": [
            ("RT", "Foro económico aborda acuerdos de energía"),
        ],
    }

    ids_by_bucket: dict[str, list[int]] = {}
    for bucket, entries in buckets.items():
        ids_by_bucket[bucket] = []
        for source, title in entries:
            art_id = _insert_article_with_scraped_at(
                temp_store,
                make_article,
                scraped_at,
                source=source,
                title=title,
                preview=(
                    f"Cobertura detallada de {source} sobre {title.lower()} "
                    "con datos verificables y contexto regional completo."
                ),
            )
            ids_by_bucket[bucket].append(art_id)
    return ids_by_bucket


# ── _parse_scraped_dt ────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("2026-12-20 10:15:30", datetime(2026, 12, 20, 10, 15, 30)),
        ("2026-12-20T10:15:30", datetime(2026, 12, 20, 10, 15, 30)),
        ("2026-12-20T10:15:30Z", datetime(2026, 12, 20, 10, 15, 30)),
        ("2026-12-20T10:15:30+00:00", datetime(2026, 12, 20, 10, 15, 30)),
        ("2026-12-20 10:15:30.123456", datetime(2026, 12, 20, 10, 15, 30, 123456)),
        ("2026-12-20T10:15:30.654321Z", datetime(2026, 12, 20, 10, 15, 30, 654321)),
        ("  2026-12-20T10:15:30+00:00  ", datetime(2026, 12, 20, 10, 15, 30)),
        ("2026-12-20", datetime(2026, 12, 20, 0, 0, 0)),
    ],
)
def test_parse_scraped_dt_valid_formats(raw, expected):
    assert pasquin_selection._parse_scraped_dt(raw) == expected


@pytest.mark.parametrize("raw", [None, "", "   ", "no-es-una-fecha", "2026-99-99 10:00:00"])
def test_parse_scraped_dt_invalid_returns_none(raw):
    assert pasquin_selection._parse_scraped_dt(raw) is None


# ── _frescura_suave ──────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("scraped_at", "max_bonus", "expected"),
    [
        ("2026-12-20 12:00:00", 4.0, 4.0),  # 0h exactas
        ("2026-12-20 15:00:00", 4.0, 4.0),  # futuro (< 0h)
        ("2026-12-19 12:00:00", 4.0, 3.0),  # 24h -> 75%
        ("2026-12-18 12:00:00", 4.0, 2.0),  # 48h -> 50%
        ("2026-12-18 12:00:00", 10.0, 5.0),  # bonus custom
        ("2026-12-16 12:00:00", 4.0, 0.0),  # 96h exactas
        ("2026-12-15 00:00:00", 4.0, 0.0),  # > 96h
        (None, 4.0, 0.0),
        ("invalido", 4.0, 0.0),
    ],
)
def test_frescura_suave_boundaries(fixed_now, scraped_at, max_bonus, expected):
    articulo = {"scraped_at": scraped_at}
    assert pasquin_selection._frescura_suave(articulo, fixed_now, max_bonus=max_bonus) == pytest.approx(
        expected
    )


# ── fetch_latest_articles ────────────────────────────────────────────────


@pytest.mark.parametrize("limit", [0, -1, -10])
def test_fetch_latest_articles_non_positive_limit_returns_empty(monkeypatch, temp_store, fixed_now, limit):
    _patch_clock_and_db(monkeypatch, temp_store, fixed_now)

    res = pasquin_selection.fetch_latest_articles(
        limit,
        ref_date="2026-12-10",
        article_validator=lambda *_args, **_kwargs: True,
    )

    assert res == []


def test_fetch_latest_articles_historical_ref_date_applies_upper_cutoff(
    monkeypatch, temp_store, make_article, fixed_now
):
    _patch_clock_and_db(monkeypatch, temp_store, fixed_now)

    too_old = _insert_article_with_scraped_at(
        temp_store, make_article, "2026-12-01 10:00:00", source="ANRED", title="Nota muy vieja fuera de ventana"
    )
    in_window = _insert_article_with_scraped_at(
        temp_store, make_article, "2026-12-10 10:00:00", source="ANRED", title="Nota válida dentro de la fecha"
    )
    future_after_ref = _insert_article_with_scraped_at(
        temp_store,
        make_article,
        "2026-12-11 00:00:01",
        source="ANRED",
        title="Nota posterior a la fecha de referencia",
    )

    res = pasquin_selection.fetch_latest_articles(
        10,
        ref_date="2026-12-10",
        article_validator=lambda *_args, **_kwargs: True,
    )

    returned_ids = [a["id"] for a in res]
    assert returned_ids == [in_window]
    assert too_old not in returned_ids
    assert future_after_ref not in returned_ids


def test_fetch_latest_articles_exclude_ids_and_days_override(
    monkeypatch, temp_store, make_article, fixed_now
):
    _patch_clock_and_db(monkeypatch, temp_store, fixed_now)

    old_id = _insert_article_with_scraped_at(
        temp_store, make_article, "2026-12-04 10:00:00", source="ANRED", title="Nota de hace varios días"
    )
    kept_id = _insert_article_with_scraped_at(
        temp_store, make_article, "2026-12-10 10:00:00", source="LAVACA", title="Nota reciente conservada"
    )
    excluded_id = _insert_article_with_scraped_at(
        temp_store, make_article, "2026-12-10 11:00:00", source="FARCO", title="Nota excluida manualmente"
    )

    res_default = pasquin_selection.fetch_latest_articles(
        10,
        exclude_ids={excluded_id},
        ref_date="2026-12-10",
        article_validator=lambda *_args, **_kwargs: True,
    )
    assert [a["id"] for a in res_default] == [kept_id]

    res_wide = pasquin_selection.fetch_latest_articles(
        10,
        exclude_ids={excluded_id},
        ref_date="2026-12-10",
        days=10,
        article_validator=lambda *_args, **_kwargs: True,
    )
    assert {a["id"] for a in res_wide} == {kept_id, old_id}


def test_fetch_latest_articles_profiles_and_alt_first_alias(
    monkeypatch, temp_store, make_article, fixed_now
):
    _patch_clock_and_db(monkeypatch, temp_store, fixed_now)
    _seed_diverse_pool(temp_store, make_article, "2026-12-10 10:00:00")
    validator = lambda *_args, **_kwargs: True  # noqa: E731

    comunitario = pasquin_selection.fetch_latest_articles(
        10, ref_date="2026-12-10", perfil="comunitario", article_validator=validator
    )
    equilibrado = pasquin_selection.fetch_latest_articles(
        10, ref_date="2026-12-10", perfil="equilibrado", article_validator=validator
    )
    cables = pasquin_selection.fetch_latest_articles(
        10, ref_date="2026-12-10", perfil="cables", article_validator=validator
    )
    alt_forced = pasquin_selection.fetch_latest_articles(
        10, ref_date="2026-12-10", perfil="cables", alt_first=True, article_validator=validator
    )

    assert len(comunitario) == 10
    assert len(equilibrado) == 10
    assert len(cables) == 10

    com_buckets = [a["_bucket"] for a in comunitario]
    eq_buckets = [a["_bucket"] for a in equilibrado]
    cab_buckets = [a["_bucket"] for a in cables]

    # Comunitario prioriza comunitarias_ar + zo_strict + sur_global + factcheck
    assert com_buckets.count("comunitarias_ar") >= 3
    assert com_buckets.count("zo_strict") >= 2
    assert "factcheck" in com_buckets

    # Cables prioriza cables_es + cables_en más que comunitario
    cables_share_cab = cab_buckets.count("cables_es") + cab_buckets.count("cables_en")
    cables_share_com = com_buckets.count("cables_es") + com_buckets.count("cables_en")
    assert cables_share_cab > cables_share_com

    # Equilibrado mezcla cables, comunitarias, zona oeste y sur global
    assert {"cables_es", "comunitarias_ar", "zo_strict", "sur_global"}.issubset(set(eq_buckets))

    # alt_first=True fuerza perfil comunitario sobre perfil='cables'
    assert [a["id"] for a in alt_forced] == [a["id"] for a in comunitario]


def test_fetch_latest_articles_allow_enrichment_candidates(
    monkeypatch, temp_store, make_article, fixed_now
):
    _patch_clock_and_db(monkeypatch, temp_store, fixed_now)

    short_preview_id = _insert_article_with_scraped_at(
        temp_store,
        make_article,
        "2026-12-10 10:00:00",
        source="ANRED",
        title="Asamblea laboral aprueba plan de lucha regional",
        preview="Corto.",
    )
    long_rejected_id = _insert_article_with_scraped_at(
        temp_store,
        make_article,
        "2026-12-10 10:00:00",
        source="LAVACA",
        title="Contenido bloqueado pese a preview completo",
        preview=(
            "Este resumen supera ampliamente los cien caracteres para simular un copete ya completo "
            "que no debería rescatarse cuando falla el validador editorial."
        ),
    )
    short_bad_title_id = _insert_article_with_scraped_at(
        temp_store,
        make_article,
        "2026-12-10 10:00:00",
        source="FARCO",
        title="Contenido bloqueado incluso con probe",
        preview="Breve.",
    )

    def _validator(article: dict, check_femicidio: bool = False) -> bool:
        if "bloqueado" in article["title"]:
            return False
        return len((article.get("preview") or "").strip()) >= 30

    sin_enriquecer = pasquin_selection.fetch_latest_articles(
        10,
        ref_date="2026-12-10",
        article_validator=_validator,
        allow_enrichment_candidates=False,
    )
    assert sin_enriquecer == []

    con_enriquecer = pasquin_selection.fetch_latest_articles(
        10,
        ref_date="2026-12-10",
        article_validator=_validator,
        allow_enrichment_candidates=True,
    )
    ids = [a["id"] for a in con_enriquecer]
    assert ids == [short_preview_id]
    assert long_rejected_id not in ids
    assert short_bad_title_id not in ids
