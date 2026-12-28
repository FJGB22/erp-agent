"""Fill DATABASE_URL with made-up data for a fictional parts distributor.

Usage: python -m erp_agent.seed
"""

import random
from datetime import date, timedelta

from erp_agent.db import connect, create_schema, database_url

BRANCHES = [("JKT", "Jakarta"), ("SBY", "Surabaya"), ("MDN", "Medan"), ("BPN", "Balikpapan")]
BRANCH_WEIGHTS = [5, 3, 2, 4]
PRODUCTS = [
    ("FLT-001", "Oil Filter"),
    ("FLT-002", "Fuel Filter"),
    ("FLT-003", "Air Filter"),
    ("BLT-001", "Fan Belt"),
    ("BRG-001", "Ball Bearing"),
    ("HYD-001", "Hydraulic Hose"),
    ("SEA-001", "Seal Kit"),
    ("BRK-001", "Brake Pad"),
]
CUSTOMERS = [f"Customer {n:02d}" for n in range(1, 21)]
DEPARTMENTS = {
    "Logistics": (20, 60),
    "Sales": (10, 40),
    "Warehouse": (10, 30),
    "IT": (5, 25),
    "HR": (5, 15),
}
HISTORY_DAYS = 180
INVOICE_COUNT = 600


def seed(conn, today: date) -> None:
    # A fixed seed gives everyone the same figures for the same day.
    rng = random.Random(42)
    create_schema(conn)
    with conn.cursor() as cur:
        cur.executemany("INSERT INTO branches (code, name) VALUES (%s, %s)", BRANCHES)
        cur.executemany("INSERT INTO products (sku, name) VALUES (%s, %s)", PRODUCTS)
        branch_ids = [r["id"] for r in cur.execute("SELECT id FROM branches ORDER BY id")]
        product_ids = [r["id"] for r in cur.execute("SELECT id FROM products ORDER BY id")]

        cur.executemany(
            "INSERT INTO stock (branch_id, product_id, quantity) VALUES (%s, %s, %s)",
            [
                (b, p, 0 if rng.random() < 0.15 else rng.randint(1, 200))
                for b in branch_ids
                for p in product_ids
            ],
        )
        cur.executemany(
            "INSERT INTO invoices (branch_id, customer, amount, issued_on, due_on, paid_on)"
            " VALUES (%s, %s, %s, %s, %s, %s)",
            [_invoice(rng, branch_ids, today) for _ in range(INVOICE_COUNT)],
        )
        cur.executemany(
            "INSERT INTO expenses (branch_id, department, amount, spent_on)"
            " VALUES (%s, %s, %s, %s)",
            _expenses(rng, branch_ids, today),
        )


def _invoice(rng: random.Random, branch_ids: list[int], today: date) -> tuple:
    issued = today - timedelta(days=rng.randint(0, HISTORY_DAYS))
    due = issued + timedelta(days=rng.choice([14, 30, 45, 60]))
    paid = issued + timedelta(days=rng.randint(5, 75))
    return (
        rng.choices(branch_ids, BRANCH_WEIGHTS)[0],
        rng.choice(CUSTOMERS),
        rng.randint(5, 150) * 1_000_000,
        issued,
        due,
        paid if paid <= today else None,
    )


def _expenses(rng: random.Random, branch_ids: list[int], today: date) -> list[tuple]:
    return [
        (b, department, rng.randint(low, high) * 1_000_000, today - timedelta(days=days_ago))
        for days_ago in range(0, HISTORY_DAYS, 15)
        for b in branch_ids
        for department, (low, high) in DEPARTMENTS.items()
    ]


def main() -> None:
    with connect(database_url(), read_only=False) as conn:
        seed(conn, date.today())
    print(f"Seeded {INVOICE_COUNT} invoices across {len(BRANCHES)} branches.")


if __name__ == "__main__":
    main()
