"""Stage 2. The queries are replaced by fakes, so this does not depend on stage 1."""

from contextlib import nullcontext

import pytest

from erp_agent.api import create_app

KEY = {"X-API-Key": "secret"}


@pytest.fixture
def calls(monkeypatch):
    """Record which query a route calls and with what, in place of running SQL."""
    seen = []

    def fake(name):
        def query(conn, *args, **kwargs):
            seen.append((name, *args, *kwargs.values()))
            return [{"from": name}]

        return query

    for name in ("out_of_stock", "top_expenses", "expected_receipts", "cash_flow"):
        monkeypatch.setattr(f"erp_agent.queries.{name}", fake(name))
    return seen


@pytest.fixture
def client():
    return create_app(lambda: nullcontext(None), api_key="secret").test_client()


def test_health_needs_no_key(client):
    assert client.get("/api/health").json == {"status": "ok"}


@pytest.mark.parametrize(
    "headers", [{}, {"X-API-Key": "wrong"}, {"X-API-Key": ""}, {"X-API-Key": "é"}]
)
def test_other_routes_need_the_right_key(client, headers):
    response = client.get("/api/sales?month=2026-11", headers=headers)
    assert response.status_code == 401
    assert "error" in response.json


def test_sales_returns_json_from_the_database(erp):
    client = create_app(lambda: nullcontext(erp), api_key="secret").test_client()
    response = client.get("/api/sales?month=2026-11", headers=KEY)
    assert response.status_code == 200
    assert response.json[0] == {"branch": "SBY", "invoice_count": 1, "sales": 400}


@pytest.mark.parametrize("url", ["/api/sales", "/api/sales?month=November"])
def test_bad_month_is_the_callers_mistake(client, url):
    response = client.get(url, headers=KEY)
    assert response.status_code == 400
    assert "2026-11" in response.json["error"]


def test_unknown_route_is_json(client):
    response = client.get("/api/nope", headers=KEY)
    assert response.status_code == 404
    assert "error" in response.json


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("/api/out-of-stock", ("out_of_stock", None)),
        ("/api/out-of-stock?branch=JKT", ("out_of_stock", "JKT")),
        ("/api/expenses?month=2026-11", ("top_expenses", "2026-11", 5)),
        ("/api/expenses?month=2026-11&limit=3", ("top_expenses", "2026-11", 3)),
        ("/api/receipts?month=2026-11", ("expected_receipts", "2026-11")),
        ("/api/cash-flow?month=2026-11", ("cash_flow", "2026-11")),
    ],
)
def test_routes_pass_their_parameters_on(client, calls, url, expected):
    response = client.get(url, headers=KEY)
    assert response.status_code == 200
    assert response.json == [{"from": expected[0]}]
    assert calls == [expected]


@pytest.mark.parametrize("limit", ["abc", "0", "-1", "51", ""])
def test_bad_limit_never_reaches_the_database(client, calls, limit):
    response = client.get(f"/api/expenses?month=2026-11&limit={limit}", headers=KEY)
    assert response.status_code == 400
    assert calls == []


def test_columns_keep_the_order_of_the_query(erp):
    client = create_app(lambda: nullcontext(erp), api_key="secret").test_client()
    body = client.get("/api/receipts?month=2026-12", headers=KEY).text
    assert body.index("branch") < body.index("invoice_count") < body.index("amount")
