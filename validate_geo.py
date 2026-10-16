"""Compatibility wrapper for the packaged geography validator."""

from runpy import run_module


if __name__ == "__main__":
    run_module("informativo_raw.validate_geo", run_name="__main__")
