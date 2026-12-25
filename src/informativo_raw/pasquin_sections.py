"""Section construction helpers for the pasquin pipeline."""

import re


def _normalizar_clave_seccion(valor: str) -> str:
    """Colapsa espacios, '/' y '_' para comparar nombres de sección."""
    return re.sub(r"[\s/_]+", "_", valor.strip().upper()).strip("_")


def armar_sections(
    articles: list[dict],
    section_mode: str = "generic",
    section_override: dict[str, str] | None = None,
    *,
    section_order: list[str],
    classifier,
) -> dict:
    """Group articles into editorial sections."""
    sections = {section: [] for section in section_order}
    sections["GENERAL"] = []
    # Mapear variantes ("ZONA OESTE", "zona_oeste", "PROVINCIAL / AMBA") a la clave real.
    canon_map = {_normalizar_clave_seccion(s): s for s in (*section_order, "GENERAL")}

    for article in articles:
        article_id = str(article["id"])
        if section_override and article_id in section_override:
            norm = _normalizar_clave_seccion(section_override[article_id])
            section = canon_map.get(norm, norm)
        else:
            section = classifier(article)
        if section not in sections:
            sections[section] = []
        sections[section].append(article)

    return sections


def resumir_para_cadena(sections: dict) -> list[str]:
    """Return representative headlines in editorial priority order."""
    priority = []
    for section in [
        "NACIONALES",
        "PROVINCIAL_AMBA",
        "INTERNACIONALES",
        "ZONA OESTE",
        "DEPORTES",
        "VERIFICACION",
    ]:
        priority.extend(sections.get(section, []))

    headlines = []
    for article in priority:
        title = (article.get("title") or "").strip()
        parts = [part.strip() for part in title.split(":", 1) if part.strip()]
        headline = parts[0] if len(parts) > 1 else title
        headline = headline.strip("\"'")
        if headline and 20 < len(headline) < 150:
            headlines.append(headline)
            if len(headlines) >= 4:
                break

    return headlines


def nombre_seccion(
    section: str,
    section_mode: str,
    section_names_map: dict[str, dict[str, str]],
) -> str:
    """Resolve a section's display name for the requested output mode."""
    return section_names_map.get(
        section_mode,
        section_names_map["generic"],
    ).get(section, section)
