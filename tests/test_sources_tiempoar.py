"""Tests para sources/tiempoar.py — TiempoArSource (WP REST API + fallback HTML)."""

from informativo_raw.sources.tiempoar import (
    TiempoArSource,
    _clean_html_text,
    _normalize_date,
)


class TestHelpers:
    def test_clean_html_text_strips_tags_and_unescapes(self):
        raw = "<p>Persecuci&#243;n &amp; <em>sanci&#243;n</em> a docentes &laquo;en lucha&raquo;.</p>\n"
        assert _clean_html_text(raw) == "Persecución & sanción a docentes «en lucha»."

    def test_clean_html_text_preserves_spacing_between_blocks(self):
        raw = "<p>Primer párrafo.</p><p>Segundo párrafo.</p>"
        assert _clean_html_text(raw) == "Primer párrafo. Segundo párrafo."

    def test_normalize_date_wp_iso(self):
        assert _normalize_date("2026-12-20T12:32:58") == "2026-12-20 12:32:58"
        assert _normalize_date("2026-12-20T12:32:58Z") == "2026-12-20 12:32:58"
        assert _normalize_date("2026-12-20T12:32:58-03:00") == "2026-12-20 12:32:58"
        assert _normalize_date("") == ""


class TestTiempoArWpApi:
    def _config(self):
        return {
            "name": "Tiempo Argentino",
            "url": "https://www.tiempoar.com.ar/",
            "wp_api_url": "https://www.tiempoar.com.ar/wp-json/wp/v2/ta_article?per_page=30",
            "article_selector": "div.article-preview",
            "title_selector": "div.title p",
            "link_selector": "div.title a[href]",
            "preview_selector": "",
        }

    def test_scrape_wp_api_success(self, monkeypatch):
        long_excerpt = "<p>" + ("Bajada extensa " * 50) + "</p>"
        payload = [
            {
                "title": {
                    "rendered": "Persecuci&#243;n en las aulas: <b>sanci&#243;n</b> &amp; reclamo",
                },
                "excerpt": {
                    "rendered": "<p>La medida incluye &laquo;veinte d&#237;as&raquo; de suspensi&#243;n.</p>\n",
                },
                "link": "https://www.tiempoar.com.ar/ta_article/docente-sancionado/",
                "date": "2026-12-20T12:32:58",
            },
            {
                # Duplicado por link -> debe ignorarse
                "title": {"rendered": "Duplicado"},
                "excerpt": {"rendered": "<p>Dup</p>"},
                "link": "https://www.tiempoar.com.ar/ta_article/docente-sancionado/",
                "date": "2026-12-20T12:32:58",
            },
            {
                "title": {"rendered": "Segunda nota con excerpt largo"},
                "excerpt": {"rendered": long_excerpt},
                "link": "https://www.tiempoar.com.ar/ta_article/segunda-nota/",
                "date": "2026-12-20T09:15:00-03:00",
            },
        ]
        calls = []

        class MockResponse:
            status_code = 200

            def raise_for_status(self):
                pass

            def json(self):
                return payload

        def mock_get(url, headers=None, timeout=None):
            calls.append((url, headers, timeout))
            return MockResponse()

        monkeypatch.setattr("requests.get", mock_get)

        source = TiempoArSource("TIEMPOAR", self._config())
        articles = source.scrape()

        assert len(calls) == 1
        assert calls[0][0] == self._config()["wp_api_url"]
        assert calls[0][2] == 20
        assert "Mozilla" in calls[0][1]["User-Agent"]

        assert len(articles) == 2
        assert articles[0] == {
            "source": "TIEMPOAR",
            "title": "Persecución en las aulas: sanción & reclamo",
            "url": "https://www.tiempoar.com.ar/ta_article/docente-sancionado/",
            "preview": "La medida incluye «veinte días» de suspensión.",
            "category": "",
            "author": "",
            "published_at": "2026-12-20 12:32:58",
        }
        assert len(articles[1]["preview"]) == 500
        assert articles[1]["published_at"] == "2026-12-20 09:15:00"

    def test_fallback_to_html_on_api_exception_ignores_h4_volanta(self, monkeypatch):
        sample_html = """<html><body>
          <div class="article-preview">
            <h4>La última gran rebelión popular</h4>
            <div class="title">
              <a href="/ta_article/2001-2026-malestar/">
                <p>2001-2026: del «que se vayan todos» al malestar sin horizonte</p>
              </a>
            </div>
            <p>Bajada o texto suelto que no debe tomarse como preview</p>
          </div>
          <div class="article-preview">
            <h4>Solo volanta sin título real</h4>
            <a href="/ta_article/solo-volanta/">Link suelto</a>
          </div>
        </body></html>"""

        class HtmlResponse:
            status_code = 200
            text = sample_html

            def raise_for_status(self):
                pass

        def mock_get(url, headers=None, timeout=None):
            if "wp-json" in url:
                raise RuntimeError("API unreachable")
            return HtmlResponse()

        monkeypatch.setattr("requests.get", mock_get)

        source = TiempoArSource("TIEMPOAR", self._config())
        articles = source.scrape()

        assert len(articles) == 1
        assert articles[0]["source"] == "TIEMPOAR"
        assert (
            articles[0]["title"]
            == "2001-2026: del «que se vayan todos» al malestar sin horizonte"
        )
        assert "La última gran rebelión popular" not in articles[0]["title"]
        assert (
            articles[0]["url"]
            == "https://www.tiempoar.com.ar/ta_article/2001-2026-malestar/"
        )
        assert articles[0]["preview"] == ""

    def test_fallback_to_html_on_api_non_200_and_empty_list(self, monkeypatch):
        sample_html = """<html><body>
          <div class="article-preview">
            <h4>Volanta que jamás debe ser título</h4>
            <div class="title">
              <a href="https://www.tiempoar.com.ar/ta_article/nota-valida/">
                <p>Título real de la nota desde portada HTML</p>
              </a>
            </div>
          </div>
        </body></html>"""

        for api_status, api_payload in [(503, []), (200, [])]:
            class ApiResponse:
                status_code = api_status

                def raise_for_status(self):
                    pass

                def json(self):
                    return api_payload

            class HtmlResponse:
                status_code = 200
                text = sample_html

                def raise_for_status(self):
                    pass

            def mock_get(url, headers=None, timeout=None):
                if "wp-json" in url:
                    return ApiResponse()
                return HtmlResponse()

            monkeypatch.setattr("requests.get", mock_get)

            source = TiempoArSource("TIEMPOAR", self._config())
            articles = source.scrape()

            assert len(articles) == 1
            assert articles[0]["title"] == "Título real de la nota desde portada HTML"
            assert articles[0]["preview"] == ""
