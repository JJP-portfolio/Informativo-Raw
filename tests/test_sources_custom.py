"""Tests offline para los scrapers custom de fuentes."""

from datetime import datetime
from unittest.mock import patch

import feedparser
import pytest
import requests

from informativo_raw.sources.anred import AnredSource
from informativo_raw.sources.ap import ApSource
from informativo_raw.sources.casarosada import CasaRosadaSource
from informativo_raw.sources.chequeado import ChequeadoSource, _extract_claim_and_verdict
from informativo_raw.sources.efe import EfeSource
from informativo_raw.sources.local_source import LocalSource
from informativo_raw.sources.na import NaSource, _separar_titulo_y_bajada_na
from informativo_raw.sources.prensalatina import PrensaLatinaSource
from informativo_raw.sources.senado import MAX_PAGES as SENADO_MAX_PAGES
from informativo_raw.sources.senado import SenadoSource
from informativo_raw.sources.wrapping_link import WrappingLinkSource
from informativo_raw.sources.xinhua import XinhuaSource


def _make_fixed_datetime(fixed_now: datetime):
    """Construye un reemplazo de datetime con now() determinista."""

    class _FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            if tz is not None:
                return fixed_now.astimezone(tz)
            return fixed_now

    return _FixedDatetime


def _feed_result(entries, *, bozo=False, bozo_exception=None):
    return feedparser.util.FeedParserDict(
        entries=entries,
        bozo=bozo,
        bozo_exception=bozo_exception,
    )


def _feed_entry(**kwargs):
    return feedparser.util.FeedParserDict(**kwargs)


# ── ANRED ────────────────────────────────────────────────────────────────────


class TestAnredSource:
    @pytest.mark.parametrize(
        ("html", "expected"),
        [
            ('<div class="date text-muted">15/12/2026</div>', "2026-12-15"),
            ('<div class="date text-muted">03/01/2026 14:30</div>', "2026-01-03"),
            ('<div class="date text-muted">15 de diciembre de 2026</div>', ""),
            ("<div>sin fecha</div>", ""),
        ],
    )
    def test_extract_date(self, html, expected):
        assert AnredSource._extract_date(html) == expected

    def test_scrape_returns_empty_on_home_error(self, monkeypatch):
        def fake_get(*args, **kwargs):
            raise requests.RequestException("timeout")

        monkeypatch.setattr("informativo_raw.sources.anred.requests.get", fake_get)
        source = AnredSource("ANRED", {})
        assert source.scrape() == []

    def test_scrape_parses_cards_dedups_and_caps_enrichment(self, monkeypatch, make_response):
        home_html = """<html><body>
          <div class="article-card">
            <a href="/nota-uno">Primera noticia relevante de ANRED</a>
          </div>
          <div class="article-card">
            <a href="https://www.anred.org/nota-uno">Duplicada con URL absoluta</a>
          </div>
          <div class="article-card">
            <a href="/nota-corta">Corta</a>
          </div>
          <div class="article-card">
            <span>Sin enlace</span>
          </div>
          <div class="article-card">
            <a href="/nota-dos" alt="Segunda noticia tomada del atributo alt"></a>
          </div>
          <div class="article-card">
            <a href="/nota-tres">Tercera noticia fuera del tope de enriquecimiento</a>
          </div>
        </body></html>"""

        detail_htmls = {
            "https://www.anred.org/nota-uno": '<html><body><div class="date text-muted">18/12/2026</div><p>Uno</p></body></html>',
            "https://www.anred.org/nota-dos": "boom",
        }
        requested_urls = []

        def fake_get(url, headers=None, timeout=None):
            requested_urls.append((url, timeout))
            if url == AnredSource.HOME_URL:
                return make_response(home_html, url=url)
            if detail_htmls[url] == "boom":
                raise requests.HTTPError("500")
            return make_response(detail_htmls[url], url=url)

        monkeypatch.setattr("informativo_raw.sources.anred.requests.get", fake_get)
        monkeypatch.setattr(
            "informativo_raw.sources.anred.preview_utils.extract_preview_from_html",
            lambda html, url: f"Preview de {url}",
        )

        source = AnredSource("ANRED", {"max_preview_enrichment": 2, "preview_timeout": 7})
        articles = source.scrape()

        assert len(articles) == 3
        assert articles[0] == {
            "source": "ANRED",
            "title": "Primera noticia relevante de ANRED",
            "url": "https://www.anred.org/nota-uno",
            "preview": "Preview de https://www.anred.org/nota-uno",
            "category": "",
            "author": "",
            "published_at": "2026-12-18",
        }
        # Error al enriquecer nota-dos no aborta el scrape
        assert articles[1]["title"] == "Segunda noticia tomada del atributo alt"
        assert articles[1]["preview"] == ""
        assert articles[1]["published_at"] == ""
        # nota-tres supera max_preview_enrichment=2 -> no se fetchea
        assert articles[2]["url"] == "https://www.anred.org/nota-tres"
        assert articles[2]["preview"] == ""
        assert requested_urls == [
            (AnredSource.HOME_URL, 30),
            ("https://www.anred.org/nota-uno", 7),
            ("https://www.anred.org/nota-dos", 7),
        ]


# ── CASAROSADA ───────────────────────────────────────────────────────────────


class TestCasaRosadaSource:
    def test_fetch_rss_parses_rss2_and_atom(self, monkeypatch, make_response):
        rss_xml = b"""<?xml version="1.0" encoding="UTF-8"?>
        <rss version="2.0"><channel>
          <item>
            <title>Comunicado oficial de hoy</title>
            <link>https://www.casarosada.gob.ar/nota-rss</link>
            <description><![CDATA[<p>Texto de bajada</p>]]></description>
            <pubDate>Fri, 18 Dec 2026 10:00:00 +0000</pubDate>
          </item>
        </channel></rss>"""
        atom_xml = b"""<?xml version="1.0" encoding="UTF-8"?>
        <feed xmlns="http://www.w3.org/2005/Atom">
          <entry>
            <title>Comunicado Atom oficial</title>
            <link href="https://www.casarosada.gob.ar/nota-atom"/>
            <summary>Resumen Atom</summary>
            <updated>2026-12-19T08:00:00Z</updated>
          </entry>
        </feed>"""

        source = CasaRosadaSource("CASAROSADA", {})

        monkeypatch.setattr(
            "informativo_raw.sources.casarosada.requests.get",
            lambda *a, **kw: make_response(content=rss_xml),
        )
        rss_items = source._fetch_rss()
        assert len(rss_items) == 1
        assert rss_items[0]["title"] == "Comunicado oficial de hoy"
        assert rss_items[0]["link"] == "https://www.casarosada.gob.ar/nota-rss"

        monkeypatch.setattr(
            "informativo_raw.sources.casarosada.requests.get",
            lambda *a, **kw: make_response(content=atom_xml),
        )
        atom_items = source._fetch_rss()
        assert len(atom_items) == 1
        assert atom_items[0]["title"] == "Comunicado Atom oficial"
        assert atom_items[0]["link"] == "https://www.casarosada.gob.ar/nota-atom"

    @pytest.mark.parametrize(
        "payload",
        [
            b"<html/>",
            b"<rss><broken>",
        ],
    )
    def test_fetch_rss_invalid_or_unknown_format_returns_none(
        self, monkeypatch, make_response, payload
    ):
        monkeypatch.setattr(
            "informativo_raw.sources.casarosada.requests.get",
            lambda *a, **kw: make_response(content=payload),
        )
        assert CasaRosadaSource("CASAROSADA", {})._fetch_rss() is None

    def test_fetch_rss_http_error_returns_none(self, monkeypatch):
        def fake_get(*args, **kwargs):
            raise requests.ConnectionError("offline")

        monkeypatch.setattr("informativo_raw.sources.casarosada.requests.get", fake_get)
        assert CasaRosadaSource("CASAROSADA", {})._fetch_rss() is None

    @pytest.mark.parametrize(
        ("published_at", "expected"),
        [
            ("2026-12-20 09:00:00", True),
            ("2026-12-18 12:00:00", True),
            ("2026-12-17 12:00:00", False),
            ("2026-12-10", False),
            ("", False),
            ("fecha-invalida", False),
        ],
    )
    def test_is_recent(self, monkeypatch, fixed_now, published_at, expected):
        monkeypatch.setattr(
            "informativo_raw.sources.casarosada.datetime",
            _make_fixed_datetime(fixed_now),
        )
        assert CasaRosadaSource("CASAROSADA", {})._is_recent(published_at) is expected

    def test_fetch_preview_truncates_and_handles_error(self, monkeypatch, make_response):
        monkeypatch.setattr(
            "informativo_raw.sources.casarosada.requests.get",
            lambda *a, **kw: make_response("<html><p>ok</p></html>"),
        )
        monkeypatch.setattr(
            "informativo_raw.sources.casarosada.preview_utils.extract_preview_from_html",
            lambda html, url: "x" * 620,
        )
        source = CasaRosadaSource("CASAROSADA", {})
        assert len(source._fetch_preview("https://www.casarosada.gob.ar/a")) == 500

        def fake_fail(*args, **kwargs):
            raise requests.Timeout("timeout")

        monkeypatch.setattr("informativo_raw.sources.casarosada.requests.get", fake_fail)
        assert source._fetch_preview("https://www.casarosada.gob.ar/b") == ""

    def test_scrape_enriches_only_recent_empty_previews_and_dedups(
        self, monkeypatch, fixed_now
    ):
        monkeypatch.setattr(
            "informativo_raw.sources.casarosada.datetime",
            _make_fixed_datetime(fixed_now),
        )
        source = CasaRosadaSource("CASAROSADA", {})
        items = [
            {
                "title": "Reciente sin preview",
                "link": "https://www.casarosada.gob.ar/reciente",
                "preview": "",
                "published_at": "2026-12-19 10:00:00",
                "author": "Prensa",
                "category": "Gobierno",
            },
            {
                "title": "Duplicado",
                "link": "https://www.casarosada.gob.ar/reciente",
                "preview": "otro",
                "published_at": "2026-12-19 10:00:00",
            },
            {
                "title": "Reciente con preview",
                "link": "https://www.casarosada.gob.ar/con-preview",
                "preview": "Ya tiene bajada",
                "published_at": "2026-12-19 09:00:00",
            },
            {
                "title": "Viejo sin preview",
                "link": "https://www.casarosada.gob.ar/viejo",
                "preview": "",
                "published_at": "2026-12-15 09:00:00",
            },
            {
                "title": "Reciente sin preview encontrado",
                "link": "https://www.casarosada.gob.ar/vacio",
                "preview": "",
                "published_at": "2026-12-20 08:00:00",
            },
            {
                "title": "",
                "link": "https://www.casarosada.gob.ar/sin-titulo",
            },
        ]
        fetched = []

        def fake_fetch_preview(url):
            fetched.append(url)
            if url.endswith("/reciente"):
                return "Preview enriquecido"
            return ""

        monkeypatch.setattr(source, "_fetch_rss", lambda: items)
        monkeypatch.setattr(source, "_fetch_preview", fake_fetch_preview)

        articles = source.scrape()

        assert len(articles) == 4
        assert fetched == [
            "https://www.casarosada.gob.ar/reciente",
            "https://www.casarosada.gob.ar/vacio",
        ]
        assert articles[0]["preview"] == "Preview enriquecido"
        assert articles[0]["author"] == "Prensa"
        assert articles[0]["category"] == "Gobierno"
        assert articles[1]["preview"] == "Ya tiene bajada"
        assert articles[2]["preview"] == ""
        assert articles[3]["preview"] == ""

    def test_scrape_returns_empty_when_rss_unavailable(self, monkeypatch):
        source = CasaRosadaSource("CASAROSADA", {})
        monkeypatch.setattr(source, "_fetch_rss", lambda: None)
        assert source.scrape() == []


# ── SENADO ───────────────────────────────────────────────────────────────────


def _senado_page_html(items: list[tuple[str, str, str, str]]) -> str:
    rows = "\n".join(
        f"""
        <div class="row">
          <h1><a href="{href}">{title}</a></h1>
          <div style="text-align: justify">{preview}</div>
          <span class="meta-data">{date}</span>
        </div>
        """
        for title, href, preview, date in items
    )
    return f"""<html><body>
      <div class="tab-pane active">{rows}</div>
      <div class="tab-pane">
        <div class="row"><h1><a href="/inactivo">No debe leerse</a></h1></div>
      </div>
    </body></html>"""


class TestSenadoSource:
    def test_extract_page_ignores_inactive_tab_and_invalid_links(self):
        html = """<html><body>
          <div class="tab-pane active">
            <div class="row">
              <h1><a href="/prensa/eventos/101">Reunión de comisión</a></h1>
              <div style="text-align: justify">Se debatió el proyecto federal.</div>
              <span class="meta-data">18/12/2026</span>
            </div>
            <div class="row">
              <h1><a href="#ancla">Ignorar ancla</a></h1>
            </div>
            <div class="row">
              <p>Sin h1 link</p>
            </div>
          </div>
          <div class="tab-pane">
            <div class="row">
              <h1><a href="/prensa/eventos/999">Tab inactivo</a></h1>
            </div>
          </div>
        </body></html>"""
        extracted = SenadoSource("SENADO", {}).extract_page(html)
        assert extracted == [
            {
                "title": "Reunión de comisión",
                "url": "https://www.senado.gob.ar/prensa/eventos/101",
                "preview": "Se debatió el proyecto federal.",
                "category": "",
                "author": "",
                "published_at": "18/12/2026",
            }
        ]

    def test_scrape_stops_early_when_page_has_less_than_8_items(self, monkeypatch, make_response):
        page1 = _senado_page_html(
            [(f"Nota {i}", f"/prensa/eventos/{i}", f"Prev {i}", "20/12/2026") for i in range(7)]
        )
        calls = []

        def fake_get(url, headers=None, timeout=None):
            calls.append(url)
            return make_response(page1, url=url)

        monkeypatch.setattr("informativo_raw.sources.senado.requests.get", fake_get)
        articles = SenadoSource("SENADO", {}).scrape()

        assert calls == [SenadoSource.BASE_URL]
        assert len(articles) == 7

    def test_scrape_paginates_dedups_and_stops_on_short_second_page(
        self, monkeypatch, make_response
    ):
        page1_items = [
            (f"Nota {i}", f"/prensa/eventos/{i}", f"Prev {i}", "20/12/2026") for i in range(1, 9)
        ]
        page2_items = [
            ("Nota 8 duplicada", "/prensa/eventos/8", "Dup", "20/12/2026"),
            ("Nota 9", "/prensa/eventos/9", "Prev 9", "19/12/2026"),
        ]
        pages = {
            SenadoSource.BASE_URL: _senado_page_html(page1_items),
            f"{SenadoSource.BASE_URL}?page=2": _senado_page_html(page2_items),
        }
        calls = []

        def fake_get(url, headers=None, timeout=None):
            calls.append(url)
            return make_response(pages[url], url=url)

        monkeypatch.setattr("informativo_raw.sources.senado.requests.get", fake_get)
        articles = SenadoSource("SENADO", {}).scrape()

        assert calls == [SenadoSource.BASE_URL, f"{SenadoSource.BASE_URL}?page=2"]
        assert len(articles) == 9
        assert articles[-1]["url"] == "https://www.senado.gob.ar/prensa/eventos/9"

    def test_scrape_respects_max_pages_and_handles_empty_or_failed_pages(
        self, monkeypatch, make_response
    ):
        calls = []

        def fake_get(url, headers=None, timeout=None):
            calls.append(url)
            page_num = 1 if "?page=" not in url else int(url.split("?page=")[1])
            items = [
                (f"P{page_num}-{i}", f"/prensa/eventos/p{page_num}-{i}", "", "20/12/2026")
                for i in range(8)
            ]
            return make_response(_senado_page_html(items), url=url)

        monkeypatch.setattr("informativo_raw.sources.senado.requests.get", fake_get)
        articles = SenadoSource("SENADO", {}).scrape()

        assert len(calls) == SENADO_MAX_PAGES
        assert len(articles) == SENADO_MAX_PAGES * 8

        monkeypatch.setattr(
            "informativo_raw.sources.senado.requests.get",
            lambda *a, **kw: (_ for _ in ()).throw(requests.RequestException("down")),
        )
        assert SenadoSource("SENADO", {}).scrape() == []

        monkeypatch.setattr(
            "informativo_raw.sources.senado.requests.get",
            lambda *a, **kw: make_response("<html><body></body></html>"),
        )
        assert SenadoSource("SENADO", {}).scrape() == []


# ── CHEQUEADO ────────────────────────────────────────────────────────────────


class TestChequeadoSource:
    @pytest.mark.parametrize(
        ("title", "preview", "expected_claim", "expected_verdict"),
        [
            ('“El déficit bajó 50%”: esto es falso', "", "El déficit bajó 50%", "Falso"),
            ('«Subieron los salarios reales», verdadero', "", "Subieron los salarios reales", "Verdadero"),
            ('"La inflación fue cero": es engañoso', "", "La inflación fue cero", "Engañoso"),
            ("Declaración sobre tarifas", "El dato resulta cierto según INDEC.", "", "Cierto"),
            ("Frase exagerada en debate", "", "", "Apresurado"),
            ("Cálculo discutible del ministerio", "", "", "Discutible"),
            ("Promesa sin sustento técnico", "", "", "Insostenible"),
            ("Afirmación viral", "Pero no es así según registros.", "", "Falso"),
            ("Explicador sin etiqueta", "Análisis metodológico.", "", ""),
        ],
    )
    def test_extract_claim_and_verdict(self, title, preview, expected_claim, expected_verdict):
        claim, verdict = _extract_claim_and_verdict(title, preview)
        assert claim == expected_claim
        assert verdict == expected_verdict

    def test_scrape_handles_exception_and_empty_bozo(self, monkeypatch):
        monkeypatch.setattr(
            "informativo_raw.sources.chequeado.feedparser.parse",
            lambda url: (_ for _ in ()).throw(RuntimeError("rss down")),
        )
        assert ChequeadoSource("CHEQUEADO", {}).scrape() == []

        monkeypatch.setattr(
            "informativo_raw.sources.chequeado.feedparser.parse",
            lambda url: _feed_result([], bozo=True, bozo_exception=ValueError("bad xml")),
        )
        assert ChequeadoSource("CHEQUEADO", {}).scrape() == []

    def test_scrape_uses_content_encoded_dedups_and_sets_factcheck_fields(self, monkeypatch):
        long_html = "<p>" + ("Contenido largo " * 45) + "</p>"
        entries = [
            _feed_entry(
                title='«El boleto aumentó 400%»: es falso',
                link="https://chequeado.com/nota-1",
                description="",
                content=[{"value": long_html}],
                published_parsed=(2026, 12, 19, 14, 30, 0, 0, 0, 0),
                author="Redacción",
                tags=[{"term": "Economía"}],
            ),
            _feed_entry(
                title="Duplicada",
                link="https://chequeado.com/nota-1",
                description="<p>dup</p>",
            ),
            _feed_entry(
                title="Sin link",
                link="",
                description="<p>skip</p>",
            ),
            _feed_entry(
                title="Segunda nota con updated_parsed y description",
                link="https://chequeado.com/nota-2",
                description="<div>Dato <b>verdadero</b> confirmado.</div>",
                updated_parsed=(2026, 12, 18, 8, 15, 0, 0, 0, 0),
            ),
        ]
        monkeypatch.setattr(
            "informativo_raw.sources.chequeado.feedparser.parse",
            lambda url: _feed_result(entries, bozo=True, bozo_exception="warning"),
        )
        articles = ChequeadoSource("CHEQUEADO", {}).scrape()

        assert len(articles) == 2
        assert articles[0]["source"] == "CHEQUEADO"
        assert articles[0]["published_at"] == "2026-12-19 14:30:00"
        assert articles[0]["author"] == "Redacción"
        assert articles[0]["category"] == "Economía"
        assert len(articles[0]["preview"]) == 500
        assert "<p>" not in articles[0]["preview"]
        assert articles[0]["_factcheck_claim"] == "El boleto aumentó 400%"
        assert articles[0]["_factcheck_verdict"] == "Falso"
        assert articles[1]["preview"] == "Dato verdadero confirmado."
        assert articles[1]["published_at"] == "2026-12-18 08:15:00"
        assert articles[1]["_factcheck_verdict"] == "Verdadero"


# ── LOCAL SOURCE ─────────────────────────────────────────────────────────────


class TestLocalSource:
    def test_fetch_html_sends_extra_headers_and_handles_error(self, monkeypatch, make_response):
        captured = {}

        def fake_get(url, headers=None, timeout=None):
            captured["url"] = url
            captured["headers"] = headers
            return make_response("<html>ok</html>")

        monkeypatch.setattr("informativo_raw.sources.local_source.requests.get", fake_get)
        src = LocalSource(
            "ZOESTE",
            {"url": "https://local.test/", "extra_headers": {"X-Custom": "1"}},
        )
        assert src.fetch_html() == "<html>ok</html>"
        assert captured["url"] == "https://local.test"
        assert captured["headers"]["X-Custom"] == "1"

        monkeypatch.setattr(
            "informativo_raw.sources.local_source.requests.get",
            lambda *a, **kw: (_ for _ in ()).throw(requests.Timeout("timeout")),
        )
        assert src.fetch_html() is None

    def test_scrape_strategies_1_to_4_dedup_and_enrichment_cap(self, monkeypatch, make_response):
        html = """<html><body>
          <h2 class="entry-title"><a href="/nota-wp-1">Título WordPress número uno</a></h2>
          <h2 class="entry-title"><a href="https://local.test/nota-wp-1">Duplicada absoluta</a></h2>
          <h2 class="entry-title"><a href="#salto">Enlace con ancla ignorado</a></h2>
          <h2 class="entry-title"><a href="javascript:void(0)">Enlace JS ignorado</a></h2>
          <h2 class="entry-title"><a href="/corta">Corto</a></h2>
          <article>
            <h3><a href="/nota-article-2">Título dentro de etiqueta article</a></h3>
          </article>
          <h2><a href="/nota-h2-3">Título dentro de encabezado h2 suelto</a></h2>
          <a href="/2026/12/20/nota-fecha-4">Título con patrón de fecha en URL</a>
          <a href="https://local.test/fallback-no-debe-entrar">Enlace genérico no usado en estrategia 5</a>
        </body></html>"""
        enriched = []

        def fake_enrich(url, timeout=10):
            enriched.append((url, timeout))
            return f"Enriquecido {url}"

        monkeypatch.setattr(
            "informativo_raw.sources.local_source.requests.get",
            lambda *a, **kw: make_response(html),
        )
        monkeypatch.setattr(
            "informativo_raw.sources.local_source.preview_utils.fetch_and_enrich",
            fake_enrich,
        )

        src = LocalSource(
            "UNMEDIO",
            {
                "url": "https://local.test/",
                "max_preview_enrichment": 2,
                "preview_timeout": 5,
            },
        )
        articles = src.scrape()

        assert [a["url"] for a in articles] == [
            "https://local.test/nota-wp-1",
            "https://local.test/nota-article-2",
            "https://local.test/nota-h2-3",
            "https://local.test/2026/12/20/nota-fecha-4",
        ]
        assert enriched == [
            ("https://local.test/nota-wp-1", 5),
            ("https://local.test/nota-article-2", 5),
        ]
        assert articles[0]["preview"] == "Enriquecido https://local.test/nota-wp-1"
        assert articles[1]["preview"] == "Enriquecido https://local.test/nota-article-2"
        assert articles[2]["preview"] == ""
        assert articles[3]["preview"] == ""

    def test_scrape_strategy_5_fallback_skips_utility_urls(self, monkeypatch, make_response):
        html = """<html><body>
          <a href="https://local.test/nota-valida-final">Noticia rescatada por fallback genérico</a>
          <a href="https://local.test/nota-valida-final">Noticia rescatada duplicada por URL</a>
          <a href="https://local.test/category/politica">Categoría que debe omitirse</a>
          <a href="https://local.test/author/redaccion">Autor que debe omitirse</a>
          <a href="/relativa-sin-http">Relativa ignorada en fallback</a>
        </body></html>"""
        monkeypatch.setattr(
            "informativo_raw.sources.local_source.requests.get",
            lambda *a, **kw: make_response(html),
        )
        src = LocalSource("PRIMPLANO", {"url": "https://local.test/"})
        articles = src.scrape()

        assert len(articles) == 1
        assert articles[0]["url"] == "https://local.test/nota-valida-final"
        assert articles[0]["title"] == "Noticia rescatada por fallback genérico"


# ── WRAPPING LINK (C5N) ──────────────────────────────────────────────────────


class TestWrappingLinkSource:
    def test_c5n_relative_urls_preview_dedup_and_filters(self, monkeypatch, make_response):
        html = """<html><body>
          <a class="news-article" href="/politica/nota-1">
            <h2>Titular principal de C5N</h2>
            <p class="summary">Bajada dentro del wrapper</p>
          </a>
          <a class="news-article" href="https://www.c5n.com/politica/nota-1">
            <h2>Duplicado absoluto de C5N</h2>
          </a>
          <a class="news-article" href="/politica/nota-sin-preview">
            <h2>Segunda nota sin bajada</h2>
          </a>
          <a class="news-article" href="/politica/corta">
            <h2>Corta</h2>
          </a>
          <a class="news-article" href="#ancla">
            <h2>Ancla que no sirve</h2>
          </a>
          <a class="news-article" href="javascript:void(0)">
            <h2>JavaScript ignorado</h2>
          </a>
          <a class="news-article" href="mailto:info@c5n.com">
            <h2>Esquema mailto ignorado</h2>
          </a>
          <a class="news-article" href="/politica/sin-h2">
            <span>Solo span sin título</span>
          </a>
        </body></html>"""
        captured = {}

        def fake_get(url, headers=None, timeout=None):
            captured["headers"] = headers
            captured["timeout"] = timeout
            return make_response(html, url=url)

        monkeypatch.setattr("informativo_raw.sources.wrapping_link.requests.get", fake_get)
        src = WrappingLinkSource(
            "C5N",
            {
                "url": "https://www.c5n.com/",
                "wrapper_selector": "a.news-article",
                "title_selector": "h2",
                "preview_selector": "p.summary",
                "min_title_len": 10,
                "timeout": 12,
                "extra_headers": {"Accept-Language": "es-AR"},
            },
        )
        articles = src.scrape()

        assert captured["timeout"] == 12
        assert captured["headers"]["Accept-Language"] == "es-AR"
        assert articles == [
            {
                "source": "C5N",
                "title": "Titular principal de C5N",
                "url": "https://www.c5n.com/politica/nota-1",
                "preview": "Bajada dentro del wrapper",
                "category": "",
                "author": "",
                "published_at": "",
            },
            {
                "source": "C5N",
                "title": "Segunda nota sin bajada",
                "url": "https://www.c5n.com/politica/nota-sin-preview",
                "preview": "",
                "category": "",
                "author": "",
                "published_at": "",
            },
        ]

    def test_scrape_returns_empty_on_error_and_supports_empty_title_selector(
        self, monkeypatch, make_response
    ):
        monkeypatch.setattr(
            "informativo_raw.sources.wrapping_link.requests.get",
            lambda *a, **kw: (_ for _ in ()).throw(requests.RequestException("fail")),
        )
        src = WrappingLinkSource("INFOBAE", {"url": "https://infobae.test/", "title_selector": ""})
        assert src.scrape() == []

        html = '<a class="news-article" href="/nota"><h4>Titular encontrado con fallback h4</h4></a>'
        monkeypatch.setattr(
            "informativo_raw.sources.wrapping_link.requests.get",
            lambda *a, **kw: make_response(html),
        )
        articles = src.scrape()
        assert len(articles) == 1
        assert articles[0]["title"] == "Titular encontrado con fallback h4"


# ── EFE ──────────────────────────────────────────────────────────────────────


class TestEfeSource:
    def test_scrape_uses_news_url_extracts_category_and_dedups(self, monkeypatch, make_response):
        html = """<html><body>
          <a href="/mundo/2026-12-20/cumbre-climatica-acuerdo">Cumbre climática logra acuerdo histórico</a>
          <a href="/mundo/2026-12-20/cumbre-climatica-acuerdo">Duplicado exacto de la misma cumbre</a>
          <a href="https://efe.com/economia/2026-12-19/inflacion-regional">Inflación regional desacelera en diciembre</a>
          <a href="/mundo/2026-12-20/muy-corta">Muy corta</a>
        </body></html>"""
        calls = []

        def fake_get(url, headers=None, timeout=None):
            calls.append(url)
            return make_response(html, url=url)

        monkeypatch.setattr("informativo_raw.sources.efe.requests.get", fake_get)
        articles = EfeSource("EFE", {}).scrape()

        assert calls == [EfeSource.NEWS_URL]
        assert articles == [
            {
                "source": "EFE",
                "title": "Cumbre climática logra acuerdo histórico",
                "url": "https://efe.com/mundo/2026-12-20/cumbre-climatica-acuerdo",
                "preview": "",
                "category": "mundo",
                "author": "",
                "published_at": "",
            },
            {
                "source": "EFE",
                "title": "Inflación regional desacelera en diciembre",
                "url": "https://efe.com/economia/2026-12-19/inflacion-regional",
                "preview": "",
                "category": "economia",
                "author": "",
                "published_at": "",
            },
        ]

    def test_scrape_falls_back_to_home_url_and_slash_date_regex(self, monkeypatch, make_response):
        fallback_html = """<html><body>
          <a href="/2026/12/20/nota-fallback-valida">Noticia con formato de fecha con barras</a>
          <a href="/sin-fecha/otra-nota">Enlace sin fecha que debe ignorarse</a>
        </body></html>"""
        calls = []

        def fake_get(url, headers=None, timeout=None):
            calls.append(url)
            if url == EfeSource.NEWS_URL:
                raise requests.HTTPError("404")
            return make_response(fallback_html, url=url)

        monkeypatch.setattr("informativo_raw.sources.efe.requests.get", fake_get)
        articles = EfeSource("EFE", {}).scrape()

        assert calls == [EfeSource.NEWS_URL, EfeSource.HOME_URL]
        assert len(articles) == 1
        assert articles[0]["url"] == "https://efe.com/2026/12/20/nota-fallback-valida"

    def test_scrape_returns_empty_when_both_urls_fail(self, monkeypatch):
        monkeypatch.setattr(
            "informativo_raw.sources.efe.requests.get",
            lambda *a, **kw: (_ for _ in ()).throw(requests.ConnectionError("down")),
        )
        assert EfeSource("EFE", {}).scrape() == []


# ── NA ───────────────────────────────────────────────────────────────────────


class TestNaSource:
    @pytest.mark.parametrize(
        ("raw", "expected_title", "expected_bajada"),
        [
            ("No disponible sin conexión.", "", ""),
            (
                "Por Juan Carlos Pérez Gómez El Gobierno anunció cambios. No disponible sin conexión.",
                "El Gobierno anunció cambios.",
                "",
            ),
            (
                "Titular en primera línea\nBajada en segunda línea\nCierre",
                "Titular en primera línea",
                "Bajada en segunda línea Cierre",
            ),
            (
                "Fuerte expectativa por el balance de NvidiaLos demócratas obtendrán mayoría en la cámara",
                "Fuerte expectativa por el balance de Nvidia",
                "Los demócratas obtendrán mayoría en la cámara",
            ),
            (
                'El entrenador sostuvo: “Nos mienten"El club de La Paternal presentó un reclamo oficial',
                'El entrenador sostuvo: “Nos mienten"',
                "El club de La Paternal presentó un reclamo oficial",
            ),
        ],
    )
    def test_separar_titulo_y_bajada_na(self, raw, expected_title, expected_bajada):
        assert _separar_titulo_y_bajada_na(raw) == (expected_title, expected_bajada)

    def test_scrape_parses_heading_stuck_lead_and_plain_anchor(self, monkeypatch, make_response):
        html = """<html><body>
          <div class="item">
            <a href="/economia/dolar-hoy">
              <h2>El banco central ajustó la tasa</h2>
              <p>La medida rige desde mañana. No disponible sin conexión.</p>
            </a>
          </div>
          <div class="item">
            <a href="/politica/congreso-debate">
              <h3>Debate clave por el presupuesto anual en NvidiaLos bloques definen dictamen durante esta tarde</h3>
            </a>
          </div>
          <div class="item">
            <a href="/deportes/final-torneo">Por Ana Gómez La final del torneo se jugará\nEl estadio abrirá sus puertas temprano.</a>
          </div>
          <div class="item">
            <a href="https://externo.test/ignorar"><h2>Externo ignorado</h2></a>
          </div>
          <div class="item">
            <a href="/sociedad/vacia">No disponible sin conexión.</a>
          </div>
          <div class="item">
            <span>Sin enlace</span>
          </div>
        </body></html>"""
        monkeypatch.setattr(
            "informativo_raw.sources.na.requests.get",
            lambda *a, **kw: make_response(html),
        )
        articles = NaSource("NA", {}).scrape()

        assert len(articles) == 3
        assert articles[0] == {
            "source": "NA",
            "title": "El banco central ajustó la tasa",
            "url": "https://noticiasargentinas.com/economia/dolar-hoy",
            "preview": "La medida rige desde mañana.",
            "category": "economia",
            "author": "",
            "published_at": "",
        }
        assert articles[1]["title"] == "Debate clave por el presupuesto anual en Nvidia"
        assert articles[1]["preview"] == "Los bloques definen dictamen durante esta tarde"
        assert articles[1]["category"] == "politica"
        assert articles[2]["title"] == "La final del torneo se jugará"
        assert articles[2]["preview"] == "El estadio abrirá sus puertas temprano."
        assert articles[2]["category"] == "deportes"

    def test_scrape_returns_empty_on_error(self, monkeypatch):
        monkeypatch.setattr(
            "informativo_raw.sources.na.requests.get",
            lambda *a, **kw: (_ for _ in ()).throw(requests.Timeout("timeout")),
        )
        assert NaSource("NA", {}).scrape() == []


# ── AP ───────────────────────────────────────────────────────────────────────


class TestApSource:
    def test_scrape_selects_article_links_dedups_and_filters_short_titles(
        self, monkeypatch, make_response
    ):
        html = """<html><body>
          <a href="/article/summit-talks-123">Global leaders resume summit talks today</a>
          <a href="/article/summit-talks-123">Duplicate summit link ignored</a>
          <a href="https://apnews.com/article/economy-report-456">Central bank releases quarterly economy report</a>
          <a href="/article/short">Too short</a>
          <a href="/hub/world-news">World news hub link ignored</a>
        </body></html>"""
        monkeypatch.setattr(
            "informativo_raw.sources.ap.requests.get",
            lambda *a, **kw: make_response(html),
        )
        articles = ApSource("AP", {}).scrape()

        assert articles == [
            {
                "source": "AP",
                "title": "Global leaders resume summit talks today",
                "url": "https://apnews.com/article/summit-talks-123",
                "preview": "",
                "category": "",
                "author": "",
                "published_at": "",
            },
            {
                "source": "AP",
                "title": "Central bank releases quarterly economy report",
                "url": "https://apnews.com/article/economy-report-456",
                "preview": "",
                "category": "",
                "author": "",
                "published_at": "",
            },
        ]

    def test_scrape_returns_empty_on_error(self, monkeypatch):
        monkeypatch.setattr(
            "informativo_raw.sources.ap.requests.get",
            lambda *a, **kw: (_ for _ in ()).throw(requests.RequestException("blocked")),
        )
        assert ApSource("AP", {}).scrape() == []


# ── XINHUA ───────────────────────────────────────────────────────────────────


class TestXinhuaSource:
    def test_scrape_merges_image_and_title_extracts_date_and_filters_nav(
        self, monkeypatch, make_response
    ):
        hex_a = "a" * 32
        hex_b = "b" * 32
        hex_c = "c" * 32
        hex_d = "d" * 32
        html = f"""<html><body>
          <a href="/20261219/{hex_a}/c.html"><img src="pic.jpg"/></a>
          <a href="/20261219/{hex_a}/c.html">China   launches   new climate\n initiative</a>
          <a href="/20261219/{hex_a}/c.html">Short label</a>
          <a href="https://english.news.cn/20261218/{hex_b}/c.html">About Us and our editorial mission</a>
          <a href="/20261345/{hex_c}/c.html">Article with invalid date in URL path</a>
          <a href="/20261220/{hex_d}/c.html">Too short</a>
          <a href="/20261220/not-enough-hex/c.html">Invalid hex URL ignored</a>
          <a href="/19991220/{hex_b}/c.html">Old century URL ignored</a>
        </body></html>"""
        monkeypatch.setattr(
            "informativo_raw.sources.xinhua.requests.get",
            lambda *a, **kw: make_response(html),
        )
        src = XinhuaSource("XINHUA", {"url": "https://english.news.cn/"})
        articles = src.scrape()

        assert articles == [
            {
                "source": "XINHUA",
                "title": "China launches new climate initiative",
                "url": f"https://english.news.cn/20261219/{hex_a}/c.html",
                "preview": "",
                "category": "",
                "author": "",
                "published_at": "2026-12-19 00:00:00",
            },
            {
                "source": "XINHUA",
                "title": "Article with invalid date in URL path",
                "url": f"https://english.news.cn/20261345/{hex_c}/c.html",
                "preview": "",
                "category": "",
                "author": "",
                "published_at": "",
            },
        ]

    def test_scrape_returns_empty_on_error(self, monkeypatch):
        with patch(
            "informativo_raw.sources.xinhua.requests.get",
            side_effect=requests.HTTPError("503"),
        ):
            assert XinhuaSource("XINHUA", {"url": "https://english.news.cn/"}).scrape() == []


# ── PRENSALATINA ─────────────────────────────────────────────────────────────


class TestPrensaLatinaSource:
    def test_scrape_handles_exception_and_empty_bozo(self, monkeypatch):
        monkeypatch.setattr(
            "informativo_raw.sources.prensalatina.feedparser.parse",
            lambda url: (_ for _ in ()).throw(RuntimeError("network error")),
        )
        assert PrensaLatinaSource("PRENSALATINA", {}).scrape() == []

        monkeypatch.setattr(
            "informativo_raw.sources.prensalatina.feedparser.parse",
            lambda url: _feed_result([], bozo=True, bozo_exception=ValueError("xml error")),
        )
        assert PrensaLatinaSource("PRENSALATINA", {}).scrape() == []

    def test_scrape_extracts_dc_creator_tags_dates_and_dedups(self, monkeypatch):
        entries = [
            _feed_entry(
                title="Cumbre latinoamericana cierra con declaración",
                link="https://www.prensa-latina.cu/nota-1",
                description="<p>Resumen <em>editorial</em> importante.</p>",
                published_parsed=(2026, 12, 20, 10, 0, 0, 0, 0, 0),
                dc_creator="Corresponsal PL",
                tags=[{"term": "América Latina"}],
            ),
            _feed_entry(
                title="Duplicada",
                link="https://www.prensa-latina.cu/nota-1",
            ),
            _feed_entry(
                title="Nota con author y updated_parsed",
                link="https://www.prensa-latina.cu/nota-2",
                description="<p>" + ("Texto " * 120) + "</p>",
                updated_parsed=(2026, 12, 19, 18, 45, 0, 0, 0, 0),
                author="Redacción Central",
                dc_creator="No usar",
            ),
            _feed_entry(
                title="Nota con fecha raw fallback",
                link="https://www.prensa-latina.cu/nota-3",
                published="20/12/2026",
                published_parsed=("bad",),
            ),
            _feed_entry(title="", link="https://www.prensa-latina.cu/sin-titulo"),
        ]
        monkeypatch.setattr(
            "informativo_raw.sources.prensalatina.feedparser.parse",
            lambda url: _feed_result(entries, bozo=True, bozo_exception="minor warning"),
        )
        articles = PrensaLatinaSource("PRENSALATINA", {}).scrape()

        assert len(articles) == 3
        assert articles[0] == {
            "source": "PRENSALATINA",
            "title": "Cumbre latinoamericana cierra con declaración",
            "url": "https://www.prensa-latina.cu/nota-1",
            "preview": "Resumen editorial importante.",
            "category": "América Latina",
            "author": "Corresponsal PL",
            "published_at": "2026-12-20 10:00:00",
        }
        assert len(articles[1]["preview"]) == 500
        assert articles[1]["author"] == "Redacción Central"
        assert articles[1]["published_at"] == "2026-12-19 18:45:00"
        assert articles[2]["published_at"] == "20/12/2026"
