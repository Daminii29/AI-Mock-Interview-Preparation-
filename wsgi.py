"""WSGI entry point for production servers (Gunicorn / Render / Railway / Heroku)."""

from app import create_app

app = create_app()
