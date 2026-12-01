"""FastAPI backend exposing SwasthSathi agent, streaming traces, and monitoring APIs."""

from swasthsathi.api.server import app, create_app

__all__ = ["app", "create_app"]
