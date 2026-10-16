"""Compatibility wrapper for preview enrichment."""
from runpy import run_module
if __name__ == "__main__":
    run_module("informativo_raw.batch_enrich_previews", run_name="__main__")
