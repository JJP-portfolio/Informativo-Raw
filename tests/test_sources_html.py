import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from bs4 import BeautifulSoup
from informativo_raw.sources.html_scraper import HtmlScraperSource, _decode_response_html


class TestFetchHtml:
    """Tests for HtmlScraperSource.fetch_html()."""

    def test_fetch_html_success(self, monkeypatch):
        class MockResponse:
            text = "<html><body><h1>OK</h1></body></html>"

            def raise_for_status(self):
                pass

        def mock_get(*args, **kwargs):
            return MockResponse()

        monkeypatch.setattr("requests.get", mock_get)
        source = HtmlScraperSource(
            "TEST", {"url": "http://test.com/news", "article_selector": "div.news-item"}
        )
        result = source.fetch_html("http://test.com/news")
        assert result == "<html><body><h1>OK</h1></body></html>"

    def test_fetch_html_http_error(self, monkeypatch):
        def mock_get(*args, **kwargs):
            raise Exception("HTTP Error")

        monkeypatch.setattr("requests.get", mock_get)
        source = HtmlScraperSource(
            "TEST", {"url": "http://test.com/news", "article_selector": "div.news-item"}
        )
        result = source.fetch_html("http://test.com/news")
        assert result is None

    def test_fetch_html_timeout(self, monkeypatch):
        def mock_get(*args, **kwargs):
            raise Exception("Timeout")

        monkeypatch.setattr("requests.get", mock_get)
        source = HtmlScraperSource(
            "TEST", {"url": "http://test.com/news", "article_selector": "div.news-item"}
        )
        result = source.fetch_html("http://test.com/news")
        assert result is None


class TestExtractArticles:
    """Tests for HtmlScraperSource.extract_articles()."""

    def test_extract_articles_basic(self):
        html = """<html><body>
          <div class="news-item">
            <h2><a href="/article1">Title 1</a></h2>
            <p>Preview 1</p>
            <time datetime="2024-01-01">Jan 1</time>
          </div>
          <div class="news-item">
            <h2><a href="/article2">Title 2</a></h2>
            <p>Preview 2</p>
          </div>
        </body></html>"""

        source = HtmlScraperSource(
            "TEST", {"url": "http://test.com/news", "article_selector": "div.news-item"}
        )
        articles = source.extract_articles(html, "http://test.com")

        assert len(articles) == 2
        assert articles[0]["title"] == "Title 1"
        assert articles[0]["url"] == "http://test.com/article1"
        assert articles[0]["preview"] == "Preview 1"
        assert articles[1]["title"] == "Title 2"
        assert articles[1]["url"] == "http://test.com/article2"
        assert articles[1]["preview"] == "Preview 2"

    def test_extract_articles_skip_patterns(self):
        html = """<html><body>
          <div class="news-item">
            <h2><a href="/tag/politics">Tag Page</a></h2>
          </div>
          <div class="news-item">
            <h2><a href="/author/john-doe">Author Page</a></h2>
          </div>
          <div class="news-item">
            <h2><a href="/category/world">Category Page</a></h2>
          </div>
          <div class="news-item">
            <h2><a href="/search/?q=test">Search Page</a></h2>
          </div>
          <div class="news-item">
            <h2><a href="/login/">Login</a></h2>
          </div>
          <div class="news-item">
            <h2><a href="/article/1">Real Article</a></h2>
            <p>Real preview</p>
          </div>
        </body></html>"""

        source = HtmlScraperSource(
            "TEST", {"url": "http://test.com/news", "article_selector": "div.news-item"}
        )
        articles = source.extract_articles(html, "http://test.com")

        assert len(articles) == 1
        assert articles[0]["url"] == "http://test.com/article/1"

    def test_extract_articles_duplicate_urls(self):
        html = """<html><body>
          <div class="news-item">
            <h2><a href="/article/1">First</a></h2>
            <p>A</p>
          </div>
          <div class="news-item">
            <h2><a href="/article/1">Second (duplicate)</a></h2>
            <p>B</p>
          </div>
          <div class="news-item">
            <h2><a href="/article/2">Unique</a></h2>
            <p>C</p>
          </div>
        </body></html>"""

        source = HtmlScraperSource(
            "TEST", {"url": "http://test.com/news", "article_selector": "div.news-item"}
        )
        articles = source.extract_articles(html, "http://test.com")

        assert len(articles) == 2
        urls = [a["url"] for a in articles]
        assert urls == ["http://test.com/article/1", "http://test.com/article/2"]

    def test_extract_articles_no_articles(self):
        html = "<html><body><p>No articles here</p></body></html>"

        source = HtmlScraperSource(
            "TEST", {"url": "http://test.com/news", "article_selector": "div.news-item"}
        )
        articles = source.extract_articles(html, "http://test.com")

        assert articles == []

    def test_extract_articles_relative_links(self):
        html = """<html><body>
          <div class="news-item">
            <h2><a href="article1">Relative Link</a></h2>
            <p>Preview</p>
          </div>
        </body></html>"""

        source = HtmlScraperSource(
            "TEST", {"url": "http://test.com/news", "article_selector": "div.news-item"}
        )
        articles = source.extract_articles(html, "http://test.com/")

        assert len(articles) == 1
        assert articles[0]["url"] == "http://test.com/article1"

    def test_extract_articles_no_title_no_link(self):
        html = """<html><body>
          <div class="news-item">
            <p>Just a paragraph, no title or link</p>
          </div>
          <div class="news-item">
            <h2><a href="/article/1">Real Article</a></h2>
            <p>Preview</p>
          </div>
        </body></html>"""

        source = HtmlScraperSource(
            "TEST", {"url": "http://test.com/news", "article_selector": "div.news-item"}
        )
        articles = source.extract_articles(html, "http://test.com")

        assert len(articles) == 1
        assert articles[0]["title"] == "Real Article"
        assert articles[0]["url"] == "http://test.com/article/1"


class TestScrape:
    """Tests for HtmlScraperSource.scrape()."""

    def test_scrape_success(self, monkeypatch):
        html = """<html><body>
          <div class="news-item">
            <h2><a href="/article1">Title 1</a></h2>
            <p>Preview 1</p>
          </div>
          <div class="news-item">
            <h2><a href="/article2">Title 2</a></h2>
            <p>Preview 2</p>
          </div>
        </body></html>"""

        class MockResponse:
            text = html

            def raise_for_status(self):
                pass

        def mock_get(*args, **kwargs):
            return MockResponse()

        monkeypatch.setattr("requests.get", mock_get)

        source = HtmlScraperSource(
            "TEST", {"url": "http://test.com/news", "article_selector": "div.news-item"}
        )
        results = source.scrape()

        assert len(results) == 2
        assert results[0]["title"] == "Title 1"
        assert results[0]["url"] == "http://test.com/article1"
        assert results[0]["source"] == "TEST"
        assert results[1]["title"] == "Title 2"
        assert results[1]["url"] == "http://test.com/article2"
        assert results[1]["source"] == "TEST"

    def test_scrape_fetch_fails(self, monkeypatch):
        def mock_get(*args, **kwargs):
            raise Exception("Connection error")

        monkeypatch.setattr("requests.get", mock_get)

        source = HtmlScraperSource(
            "TEST", {"url": "http://test.com/news", "article_selector": "div.news-item"}
        )
        results = source.scrape()

        assert results == []

    def test_scrape_no_valid_articles(self, monkeypatch):
        html = "<html><body><p>No articles here</p></body></html>"

        class MockResponse:
            text = html

            def raise_for_status(self):
                pass

        def mock_get(*args, **kwargs):
            return MockResponse()

        monkeypatch.setattr("requests.get", mock_get)

        source = HtmlScraperSource(
            "TEST", {"url": "http://test.com/news", "article_selector": "div.news-item"}
        )
        results = source.scrape()

        assert results == []


class TestEdgeCases:
    """Edge case tests for extract_articles()."""

    def test_extract_articles_skip_javascript(self):
        html = """<html><body>
          <div class="news-item">
            <h2><a href="javascript:void(0)">JS Link</a></h2>
            <p>Preview</p>
          </div>
          <div class="news-item">
            <h2><a href="/article/1">Real Article</a></h2>
            <p>Real preview</p>
          </div>
        </body></html>"""

        source = HtmlScraperSource(
            "TEST", {"url": "http://test.com/news", "article_selector": "div.news-item"}
        )
        articles = source.extract_articles(html, "http://test.com")

        assert len(articles) == 1
        assert articles[0]["url"] == "http://test.com/article/1"

    def test_extract_articles_skip_hash(self):
        html = """<html><body>
          <div class="news-item">
            <h2><a href="#">Hash Link</a></h2>
            <p>Preview</p>
          </div>
          <div class="news-item">
            <h2><a href="/article/1">Real Article</a></h2>
            <p>Real preview</p>
          </div>
        </body></html>"""

        source = HtmlScraperSource(
            "TEST", {"url": "http://test.com/news", "article_selector": "div.news-item"}
        )
        articles = source.extract_articles(html, "http://test.com")

        assert len(articles) == 1
        assert articles[0]["url"] == "http://test.com/article/1"

    def test_extract_articles_multiple_selectors(self):
        html = """<html><body>
          <div class="a">
            <h2><a href="/article/1">From A</a></h2>
            <p>Preview A</p>
          </div>
          <div class="b">
            <h2><a href="/article/2">From B</a></h2>
            <p>Preview B</p>
          </div>
          <div class="c">
            <h2><a href="/article/3">From C</a></h2>
            <p>Preview C</p>
          </div>
        </body></html>"""

        source = HtmlScraperSource(
            "TEST",
            {
                "url": "http://test.com/news",
                "article_selector": "div.a, div.b",
            },
        )
        articles = source.extract_articles(html, "http://test.com")

        assert len(articles) == 2
        assert articles[0]["url"] == "http://test.com/article/1"
        assert articles[1]["url"] == "http://test.com/article/2"

    def test_extract_articles_direct_link_candidates(self):
        html = """
        <a href="/prensa/noticia/UNA-NOTICIA">
            Una noticia institucional de prueba
        </a>
        """
        source = HtmlScraperSource(
            "DIPUTADOS_NOV",
            {
                "url": "https://www.hcdn.gob.ar/prensa/",
                "article_selector": "a[href*='/prensa/noticia/']",
                "title_selector": "",
                "link_selector": "",
            },
        )

        articles = source.extract_articles(html, source.config["url"])

        assert articles == [{
            "title": "Una noticia institucional de prueba",
            "url": "https://www.hcdn.gob.ar/prensa/noticia/UNA-NOTICIA",
            "preview": "",
            "category": "",
            "author": "",
            "published_at": "",
        }]


class TestEncodingDecode:
    """Tests para _decode_response_html() y fix de mojibake UTF-8."""

    def test_decode_utf8_when_content_type_omits_charset(self, monkeypatch):
        raw_html = (
            "<html><body>"
            "<div class='jet-posts__inner-box'>"
            "<h4 class='entry-title'><a href='https://mundogremial.com/nota-1/'>"
            "La carga impositiva subió casi un 50% en 16 años"
            "</a></h4>"
            "<div class='entry-excerpt'>Reclamo gremial en toda la región</div>"
            "</div>"
            "</body></html>"
        ).encode("utf-8")

        class MojibakeResponse:
            content = raw_html
            headers = {"Content-Type": "text/html"}
            encoding = "ISO-8859-1"
            apparent_encoding = "utf-8"
            text = raw_html.decode("iso-8859-1")  # produciría "subiÃ³"

            def raise_for_status(self):
                pass

        monkeypatch.setattr("requests.get", lambda *a, **kw: MojibakeResponse())

        source = HtmlScraperSource(
            "MUNDOGREMIAL",
            {
                "url": "https://mundogremial.com/",
                "article_selector": "div.jet-posts__inner-box",
                "title_selector": "h4.entry-title",
                "link_selector": "h4.entry-title a",
                "preview_selector": "div.entry-excerpt",
            },
        )
        articles = source.scrape()

        assert len(articles) == 1
        assert articles[0]["title"] == "La carga impositiva subió casi un 50% en 16 años"
        assert "Ã" not in articles[0]["title"]
        assert articles[0]["preview"] == "Reclamo gremial en toda la región"

    def test_decode_falls_back_to_utf8_when_apparent_encoding_missing(self):
        raw = "<h1>Paro docente en Córdoba y Tucumán</h1>".encode("utf-8")

        class RespWithoutApparent:
            content = raw
            headers = {"content-type": "text/html"}
            encoding = "ISO-8859-1"
            apparent_encoding = None
            text = raw.decode("iso-8859-1")

        assert _decode_response_html(RespWithoutApparent()) == "<h1>Paro docente en Córdoba y Tucumán</h1>"

    def test_decode_respects_explicit_charset_header(self):
        raw = "<h1>Texto explícito</h1>".encode("latin-1")

        class ExplicitCharsetResp:
            content = raw
            headers = {"Content-Type": "text/html; charset=ISO-8859-1"}
            encoding = "ISO-8859-1"
            apparent_encoding = "utf-8"
            text = raw.decode("latin-1")

        assert _decode_response_html(ExplicitCharsetResp()) == "<h1>Texto explícito</h1>"

