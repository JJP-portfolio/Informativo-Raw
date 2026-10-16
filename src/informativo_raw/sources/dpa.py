import logging

from informativo_raw.sources.base import register_source
from informativo_raw.sources.html_scraper import HtmlScraperSource

logger = logging.getLogger(__name__)


@register_source("DPA")
class DpaSource(HtmlScraperSource):
    def scrape(self) -> list[dict]:
        logger.warning(
            "[DPA] dpa.com connection refused (site may be blocking or unreachable). "
            "Skipping for now."
        )
        return []
