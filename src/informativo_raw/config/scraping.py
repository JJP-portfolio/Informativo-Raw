"""Runtime settings for collection and source pooling."""

USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
TIMEOUT = 30
SCRAPE_INTERVAL_MINUTES = 30
ENABLE_CLASSIFIER = True
MAX_SCRAPE_WORKERS = 8

TIER_SCRAPE_FREQUENCY = {
    "cables": 1,
    "cables_en": 3,
    "factcheck": 1,
    "mainstream": 1,
    "comunitarias": 2,
    "zonawest": 3,
    "secundarias": 4,
    "infobae": 1,
    "default": 2,
}
