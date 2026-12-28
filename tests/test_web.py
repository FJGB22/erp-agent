"""Stage 4. The page is finished, so these pass from the start."""

from contextlib import nullcontext

from werkzeug.test import Client

from erp_agent.api import create_app
from erp_agent.web import combine, create_page_app


def client():
    api = create_app(lambda: nullcontext(None), api_key="k")
    return Client(combine(api, create_page_app()))


def test_page_opens_without_a_key():
    response = client().get("/")
    assert response.status_code == 200
    assert "<title>ERP agent</title>" in response.text


def test_page_may_only_talk_to_its_own_server():
    policy = client().get("/").headers["Content-Security-Policy"]
    assert "default-src 'none'" in policy
    assert "connect-src 'self'" in policy


def test_api_paths_reach_the_api():
    assert client().get("/api/health").json == {"status": "ok"}


def test_page_never_builds_html_from_data():
    assert "innerHTML =" not in client().get("/").text
