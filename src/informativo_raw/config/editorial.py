"""Editorial scoring and filtering settings."""

from .paths import FILTER_KEYWORDS_PATH

CREDIBILITY_THRESHOLD = {
    "cables": 0.2,
    "factcheck": 0.2,
    "mainstream": 0.4,
    "comunitarias": 0.3,
    "zonawest": 0.3,
    "infobae": 0.5,
    "secundarias": 0.6,
    "default": 0.5,
}
