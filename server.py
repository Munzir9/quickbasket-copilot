"""ASGI entrypoint for Vercel FastAPI deployment."""

from copilot.api import create_app

app = create_app()
