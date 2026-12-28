from datetime import date

import pytest
from psycopg.conninfo import conninfo_to_dict

from erp_agent.db import connect, create_schema, database_url


@pytest.fixture(scope="session")
def test_url():
    url = database_url("TEST_DATABASE_URL")
    # The tests drop every table, so refuse to run against a database not named for it.
    if not conninfo_to_dict(url).get("dbname", "").endswith("_test"):
        pytest.exit("TEST_DATABASE_URL must point to a database whose name ends in _test")
    with connect(url, read_only=False) as conn:
        create_schema(conn)
    return url


@pytest.fixture
def conn(test_url):
    """A connection whose changes are undone after each test."""
    connection = connect(test_url, read_only=False)
    yield connection
    connection.rollback()
    connection.close()


@pytest.fixture
def erp(conn):
    """A tiny company whose every total can be checked by hand."""
    ids = {}
    for code, name in [("JKT", "Jakarta"), ("SBY", "Surabaya"), ("MDN", "Medan")]:
        ids[code] = conn.execute(
            "INSERT INTO branches (code, name) VALUES (%s, %s) RETURNING id", (code, name)
        ).fetchone()["id"]
    for sku, name in [("A-1", "Oil Filter"), ("B-1", "Fan Belt")]:
        ids[sku] = conn.execute(
            "INSERT INTO products (sku, name) VALUES (%s, %s) RETURNING id", (sku, name)
        ).fetchone()["id"]

    for branch, sku, quantity in [
        ("JKT", "A-1", 0),
        ("JKT", "B-1", 7),
        ("SBY", "A-1", 1),
        ("SBY", "B-1", 0),
        ("MDN", "A-1", 0),
        ("MDN", "B-1", 0),
    ]:
        conn.execute("INSERT INTO stock VALUES (%s, %s, %s)", (ids[branch], ids[sku], quantity))

    nov, dec, jan = (2026, 11), (2026, 12), (2027, 1)
    for branch, amount, issued, due, paid in [
        ("JKT", 100, date(*nov, 1), date(*dec, 1), date(*nov, 30)),
        ("JKT", 250, date(*nov, 30), date(*dec, 31), None),
        ("SBY", 400, date(*nov, 15), date(*dec, 15), date(*dec, 1)),
        ("SBY", 50, date(*dec, 1), date(*jan, 1), None),
        ("MDN", 70, date(*dec, 5), date(*dec, 20), None),
        ("JKT", 30, date(*dec, 6), date(*dec, 31), None),
    ]:
        conn.execute(
            "INSERT INTO invoices (branch_id, customer, amount, issued_on, due_on, paid_on)"
            " VALUES (%s, 'Test Customer', %s, %s, %s, %s)",
            (ids[branch], amount, issued, due, paid),
        )

    for branch, department, amount, spent in [
        ("JKT", "IT", 20, date(*nov, 1)),
        ("SBY", "IT", 25, date(*nov, 30)),
        ("JKT", "HR", 45, date(*nov, 10)),
        ("JKT", "Logistics", 90, date(*nov, 12)),
        ("JKT", "IT", 500, date(*dec, 1)),
    ]:
        conn.execute(
            "INSERT INTO expenses (branch_id, department, amount, spent_on)"
            " VALUES (%s, %s, %s, %s)",
            (ids[branch], department, amount, spent),
        )
    return conn
