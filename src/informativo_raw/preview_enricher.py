#!/usr/bin/env python3
"""
Enriquecedor de previews — extrae contenido de URLs en vivo.

Uso:
    python3 preview_enricher.py --ids "2468,2467,2466" [--timeout 30]
    
Salida: JSON con {id: preview_enriquecido}
"""

import sys
import json
import sqlite3
import logging
from informativo_raw.config import DB_PATH

import informativo_raw.preview_utils as preview_utils

logging.basicConfig(level=logging.WARNING)
logger = logging.getLogger(__name__)


DEFAULT_TIMEOUT = 10


def enrich_articles(article_ids: list[int], timeout: int = DEFAULT_TIMEOUT,
                    persist: bool = True, force_incomplete: bool = False) -> dict:
    """Enriquece previews para artículos dados. Retorna {id: preview}.
    
    Si persist=True (default), guarda el preview en la BD para uso futuro.
    Si force_incomplete=True, reintenta también previews < 100 chars o sin oración completa.
    """
    result = {}
    
    conn = None
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        for aid in article_ids:
            cursor.execute("SELECT id, url, preview FROM articles WHERE id = ?", (aid,))
            row = cursor.fetchone()
            
            if not row:
                logger.warning(f"Artículo {aid} no encontrado")
                result[aid] = ""
                continue
            
            existing = (row["preview"] or "").strip()
            likely_truncated = (
                len(existing) >= 490
                and not existing.endswith((".", "!", "?", "…"))
            ) or (
                force_incomplete
                and (
                    len(existing) < 100
                    or not any(p in existing for p in (".", "!", "?", "…"))
                )
            )
            # Reintentar previews vacíos o al límite de captura (y cortos/sin oración si force_incomplete).
            if existing and not likely_truncated:
                result[aid] = row["preview"]
                continue
            
            # Si no, fetch en vivo
            logger.info(f"Enriqueciendo preview para artículo {aid}...")
            preview = preview_utils.fetch_and_enrich(row["url"], timeout)
            result[aid] = preview
            
            # Persistir en BD si se obtuvo preview
            if persist and preview and len(preview.strip()) > 0:
                try:
                    cursor.execute("UPDATE articles SET preview = ? WHERE id = ?",
                                   (preview, aid))
                    conn.commit()
                except sqlite3.Error as e:
                    logger.warning(f"No se pudo persistir preview para {aid}: {e}")
    except sqlite3.Error as e:
        logger.error(f"Error de BD: {e}")
        return {aid: "" for aid in article_ids}
    finally:
        if conn is not None:
            conn.close()
    
    return result


def main():
    import argparse
    
    parser = argparse.ArgumentParser(description="Enriquecedor de previews")
    parser.add_argument("--ids", required=True, help="IDs separados por comas (ej: 2468,2467,2466)")
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT, help="Timeout por URL en segundos")
    parser.add_argument("--output", default="json", choices=["json", "csv"], help="Formato de salida")
    
    args = parser.parse_args()
    
    try:
        ids = [int(x.strip()) for x in args.ids.split(",")]
    except ValueError:
        print(json.dumps({"error": "IDs deben ser números separados por comas"}), file=sys.stderr)
        sys.exit(1)
    
    enriched = enrich_articles(ids, timeout=args.timeout)
    
    if args.output == "json":
        print(json.dumps(enriched, ensure_ascii=False, indent=2))
    else:  # csv
        for aid, preview in enriched.items():
            # Escapar comillas
            preview_csv = preview.replace('"', '""')
            print(f'{aid},"{preview_csv}"')


if __name__ == "__main__":
    main()
