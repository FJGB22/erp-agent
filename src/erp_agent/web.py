"""A single page that lets a person use the API from a browser."""

from pathlib import Path

from flask import Flask, Response

PAGE = Path(__file__).with_name("page.html")


def create_page_app() -> Flask:
    app = Flask(__name__)

    @app.get("/")
    def home():
        response = Response(PAGE.read_text(encoding="utf-8"), mimetype="text/html")
        # The page needs nothing from other sites, so nothing else is allowed to load.
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; "
            "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
        )
        return response

    return app


def combine(api: Flask, page: Flask):
    """Send /api/ to the API and everything else to the page.

    They stay separate apps so that the API's key check covers all of the API and none of the page.
    """

    def application(environ, start_response):
        app = api if environ["PATH_INFO"].startswith("/api/") else page
        return app(environ, start_response)

    return application
