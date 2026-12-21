"""Custom scraper for TIEMPOAR (Tiempo Argentino).

Consulta primero la WordPress REST API (`ta_article`) para obtener título
limpio, bajada/excerpt, URL y fecha de publicación. Si la API falla (error de
red, status HTTP != 200 o respuesta vacía), hace fallback limpio sobre la
portada HTML leyendo ``div.article-preview`` -> ``div.title p`` y
``div.title a[href]`` sin capturar jamás la volanta ``<h4>``.
"""

from datetime import datetime
import html as html_lib
import logging
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup
import requests

from informativo_raw.config import USER_AGENT
from informativo_raw.sources.base import BaseSource, register_source
from informativo_raw.sources.html_scraper import _decode_response_html

logger = logging.getLogger(__name__)

DEFAULT_WP_API_URL = (
    "https://www.tiempoar.com.ar/wp-json/wp/v2/ta_article?per_page=30"
)
DEFAULT_HOME_URL = "https://www.tiempoar.com.ar/"

_SKIP_URL_PATTERNS = (
    r"/(tag|author|category|search|login|register|subscribe)/",
    r"#comments",
    r"/cdn-cgi/",
    r"\.(pdf|jpg|png|gif|css|js)(\?|$)",
)


def _clean_html_text(raw: str) -> str:
    """Elimina tags HTML, decodifica entidades y normaliza espacios."""
    if not raw:
        return ""
    text = re.sub(
        r"</(?:p|div|li|h[1-6]|blockquote)\s*>|<br\s*/?>",
        " ",
        raw,
        flags=re.I,
    )
    text = re.sub(r"<[^>]+>", "", text)
    text = html_lib.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _normalize_date(date_str: str) -> str:
    """Normaliza timestamps ISO de WordPress a 'YYYY-MM-DD HH:MM:SS'."""
    if not date_str:
        return ""
    cleaned = date_str.strip()
    for fmt in (
        "%Y-%m-%dT%H:%M:%S%z",
        "%Y-%m-%dT%H:%M:%SZ",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
    ):
        try:
            return datetime.strptime(cleaned, fmt).strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
    return cleaned[:19].replace("T", " ")


@register_source("TIEMPOAR")
class TiempoArSource(BaseSource):
    """Scraper de Tiempo Argentino (WP REST API con fallback HTML seguro)."""

    def _build_headers(self) -> dict[str, str]:
        headers = {"User-Agent": USER_AGENT}
        extra = self.config.get("extra_headers", {})
        if isinstance(extra, dict):
            headers.update(extra)
        return headers

    def _scrape_wp_api(self) -> list[dict]:
        api_url = self.config.get("wp_api_url", DEFAULT_WP_API_URL)
        if not api_url:
            return []

        timeout = self.config.get("api_timeout", 20)
        try:
            resp = requests.get(
                api_url,
                headers=self._build_headers(),
                timeout=timeout,
            )
            status_code = getattr(resp, "status_code", 200)
            if status_code != 200:
                logger.warning(
                    "[%s] WP API devolvió status %s",
                    self.source_key,
                    status_code,
                )
                return []
            resp.raise_for_status()
            payload = resp.json()
        except Exception as e:
            logger.warning(
                "[%s] Error consultando WP API (%s): %s",
                self.source_key,
                api_url,
                e,
            )
            return []

        if not isinstance(payload, list) or not payload:
            logger.warning("[%s] WP API devolvió lista vacía", self.source_key)
            return []

        articles: list[dict] = []
        seen: set[str] = set()
        for item in payload:
            if not isinstance(item, dict):
                continue

            title_field = item.get("title")
            raw_title = (
                title_field.get("rendered", "")
                if isinstance(title_field, dict)
                else str(title_field or "")
            )
            title = _clean_html_text(raw_title)

            url = (item.get("link") or "").strip()
            if not title or not url or url in seen:
                continue
            seen.add(url)

            excerpt_field = item.get("excerpt")
            raw_excerpt = (
                excerpt_field.get("rendered", "")
                if isinstance(excerpt_field, dict)
                else str(excerpt_field or "")
            )
            preview = _clean_html_text(raw_excerpt)[:500]
            published_at = _normalize_date(str(item.get("date") or ""))

            articles.append(
                self.normalize(
                    {
                        "title": title,
                        "url": url,
                        "preview": preview,
                        "category": "",
                        "author": "",
                        "published_at": published_at,
                    }
                )
            )

        logger.info("[%s] WP API: %d artículos", self.source_key, len(articles))
        return articles

    def _extract_html_articles(self, html: str, base_url: str) -> list[dict]:
        soup = BeautifulSoup(html, "lxml")
        article_sel = self.config.get("article_selector", "div.article-preview")
        title_sel = self.config.get("title_selector", "div.title p")
        link_sel = self.config.get("link_selector", "div.title a[href]")
        min_len = self.config.get("min_title_len", 10)

        articles: list[dict] = []
        seen: set[str] = set()

        for card in soup.select(article_sel):
            title_el = card.select_one(title_sel)
            link_el = card.select_one(link_sel)
            if not title_el or not link_el:
                continue

            title = _clean_html_text(title_el.get_text(" ", strip=True))
            if not title or len(title) < min_len:
                continue

            href = (link_el.get("href") or "").strip()
            if not href or href.startswith("#") or href.startswith("javascript:"):
                continue

            full_url = urljoin(base_url, href)
            if not full_url.startswith("http"):
                continue
            if any(re.search(p, full_url, re.I) for p in _SKIP_URL_PATTERNS):
                continue
            if full_url in seen:
                continue
            seen.add(full_url)

            articles.append(
                self.normalize(
                    {
                        "title": title,
                        "url": full_url,
                        "preview": "",
                        "category": "",
                        "author": "",
                        "published_at": "",
                    }
                )
            )

        return articles

    def _scrape_html_fallback(self) -> list[dict]:
        url = self.config.get("url", DEFAULT_HOME_URL)
        timeout = self.config.get("timeout", 30)
        try:
            resp = requests.get(
                url,
                headers=self._build_headers(),
                timeout=timeout,
            )
            resp.raise_for_status()
            html = _decode_response_html(resp)
        except Exception as e:
            logger.warning(
                "[%s] Error en fallback HTML (%s): %s",
                self.source_key,
                url,
                e,
            )
            return []

        articles = self._extract_html_articles(html, url)
        logger.info(
            "[%s] Fallback HTML: %d artículos",
            self.source_key,
            len(articles),
        )
        return articles

    def scrape(self) -> list[dict]:
        articles = self._scrape_wp_api()
        if articles:
            return articles
        logger.info(
            "[%s] WP API sin resultados; usando fallback HTML",
            self.source_key,
        )
        return self._scrape_html_fallback()
