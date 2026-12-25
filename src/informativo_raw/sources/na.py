import logging
import re
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from informativo_raw.config import USER_AGENT
from informativo_raw.sources.base import BaseSource, register_source

logger = logging.getLogger(__name__)


def _separar_titulo_y_bajada_na(raw_text: str) -> tuple[str, str]:
    """Separa el titular de la bajada y elimina 'No disponible sin conexión' en tarjetas de NA."""
    texto = re.sub(r"\s*No disponible sin conexi[óo]n\.?\s*$", "", raw_text or "", flags=re.I).strip()
    texto = re.sub(r"^\s*Por\s+[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+(?:\s+[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+){1,3}\s*(?=[A-ZÁÉÍÓÚÑ])", "", texto)
    if not texto:
        return "", ""
    # Si hay salto de línea entre título y bajada
    if "\n" in texto:
        partes = [p.strip() for p in texto.splitlines() if p.strip()]
        if len(partes) >= 2:
            return partes[0], " ".join(partes[1:])
    # Si el extractor pegó el final del título con el inicio de la bajada:
    # ej. "...a NvidiaLos demócratas obtendrán..." o '...“Nos mienten"El club de La Paternal...'
    m = re.search(
        r"^(.{25,180}?(?:[a-záéíóúñ0-9”\"»]|años\s+\d+))([A-ZÁÉÍÓÚÑ][a-záéíóúñ]+\s+.{25,})$",
        texto,
    )
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return texto, ""


@register_source("NA")
class NaSource(BaseSource):
    HOME_URL = "https://noticiasargentinas.com/"

    def fetch_html(self, url: str | None = None) -> str | None:
        url = url or self.HOME_URL
        try:
            headers = {"User-Agent": USER_AGENT}
            resp = requests.get(url, headers=headers, timeout=30)
            resp.raise_for_status()
            return resp.text
        except Exception as e:
            logger.warning("[NA] Error fetching %s: %s", url, e)
            return None

    def scrape(self) -> list[dict]:
        html = self.fetch_html()
        if not html:
            return []
        soup = BeautifulSoup(html, "lxml")
        articles = []

        for item in soup.select("div.item"):
            a_tag = item.find("a")
            if not a_tag:
                continue
            href = a_tag.get("href", "")
            if not href or not href.startswith("/"):
                continue

            heading = item.find(["h1", "h2", "h3", "h4"]) or a_tag.find(["h1", "h2", "h3", "h4"])
            summary_el = item.find("p") or a_tag.find("p")
            if heading:
                title = heading.get_text(" ", strip=True)
                preview = summary_el.get_text(" ", strip=True) if summary_el else ""
                title, extra_prev = _separar_titulo_y_bajada_na(title)
                if not preview and extra_prev:
                    preview = extra_prev
            else:
                raw_text = a_tag.get_text("\n", strip=True)
                title, preview = _separar_titulo_y_bajada_na(raw_text)

            preview = re.sub(r"\s*No disponible sin conexi[óo]n\.?\s*$", "", preview or "", flags=re.I).strip()
            if not title:
                continue

            full_url = urljoin(self.HOME_URL, href)
            path_parts = href.strip("/").split("/")
            category = path_parts[0] if path_parts else ""

            articles.append(self.normalize({
                "title": title,
                "url": full_url,
                "preview": preview,
                "category": category,
            }))

        logger.info("[NA] Found %d articles", len(articles))
        return articles
