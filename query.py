"""Compatibility wrapper for the packaged query tool."""

from runpy import run_module


if __name__ == "__main__":
    run_module("informativo_raw.query", run_name="__main__")
