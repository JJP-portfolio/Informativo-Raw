"""Compatibility wrapper for the packaged pasquin selector."""

from runpy import run_module


if __name__ == "__main__":
    run_module("informativo_raw.pasquin_data", run_name="__main__")
