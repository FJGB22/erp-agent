from datetime import date

import psycopg
import pytest

from erp_agent.db import connect, database_url
from erp_agent.seed import INVOICE_COUNT, seed


def test_connections_cannot_write_by_default(test_url):
    with connect(test_url) as conn, pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
        conn.execute("INSERT INTO branches (code, name) VALUES ('X', 'X')")


def test_missing_url_says_what_to_do(monkeypatch):
    monkeypatch.setattr("erp_agent.db.load_dotenv", lambda: None)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(RuntimeError, match=".env"):
        database_url()


def test_seed_is_repeatable(conn):
    def total():
        seed(conn, date(2026, 12, 28))
        return conn.execute("SELECT count(*) AS n, sum(amount) AS total FROM invoices").fetchone()

    first = total()
    assert first["n"] == INVOICE_COUNT
    assert total() == first
