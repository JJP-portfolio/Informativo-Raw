"""Compatibility wrapper for the packaged API."""

from informativo_raw.api import app, run_server

__all__ = ["app", "run_server"]


if __name__ == "__main__":
    run_server()
