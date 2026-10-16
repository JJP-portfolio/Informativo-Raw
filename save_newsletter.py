"""Compatibility wrapper for the packaged newsletter tool."""

from runpy import run_module


if __name__ == "__main__":
    run_module("informativo_raw.save_newsletter", run_name="__main__")
