"""The only questions the agent may ask the database, one function each.

Months are "YYYY-MM" strings because that is what a language model will send.
"""

from datetime import date

import psycopg


def month_range(month: str) -> tuple[date, date]:
    """Return the first day of the month and the first day of the next one."""
    try:
        start = date.fromisoformat(f"{month}-01")
    except ValueError as error:
        raise ValueError(f"month must look like 2026-11, got {month!r}") from error
    if start.month == 12:
        return start, date(start.year + 1, 1, 1)
    return start, date(start.year, start.month + 1, 1)


def sales_by_branch(conn: psycopg.Connection, month: str) -> list[dict]:
    """Invoiced sales per branch in a month, highest first, including branches with none."""
    start, end = month_range(month)
    return conn.execute(
        """
        SELECT b.code AS branch,
               count(i.id) AS invoice_count,
               coalesce(sum(i.amount), 0)::bigint AS sales
        FROM branches b
        LEFT JOIN invoices i
               ON i.branch_id = b.id
              AND i.issued_on >= %(start)s
              AND i.issued_on < %(end)s
        GROUP BY b.code
        ORDER BY sales DESC, b.code
        """,
        {"start": start, "end": end},
    ).fetchall()


def out_of_stock(conn: psycopg.Connection, branch: str | None = None) -> list[dict]:
    """Products with zero stock as {branch, sku, product}, ordered by branch then sku.

    branch is a code such as "JKT"; None means every branch.
    """
    return conn.execute(
        """
        SELECT b.code AS branch,
               p.sku,
               p.name AS product
        FROM stock s
        JOIN branches b ON s.branch_id = b.id
        JOIN products p ON s.product_id = p.id
        WHERE s.quantity = 0
        """
        + ("" if branch is None else " AND b.code = %(branch)s")
        + """
        ORDER BY b.code, p.sku
        """,
        {"branch": branch},
    ).fetchall()


def top_expenses(conn: psycopg.Connection, month: str, limit: int = 5) -> list[dict]:
    """Departments that spent the most in a month as {department, total}, highest first.

    Ties are ordered by department name.
    """
    start, end = month_range(month)
    return conn.execute(
        """
        SELECT e.department,
               sum(e.amount)::bigint AS total
        FROM expenses e
        WHERE e.spent_on >= %(start)s
          AND e.spent_on < %(end)s
        GROUP BY e.department
        ORDER BY total DESC, e.department
        LIMIT %(limit)s
        """,
        {"start": start, "end": end, "limit": limit},
    ).fetchall()


def expected_receipts(conn: psycopg.Connection, month: str) -> list[dict]:
    """Unpaid invoices due in a month as {branch, invoice_count, amount}, highest first.

    Branches with nothing due are left out. Ties are ordered by branch code.
    """
    start, end = month_range(month)
    return conn.execute(
        """
        SELECT b.code AS branch,
               count(i.id) AS invoice_count,
               sum(i.amount)::bigint AS amount
        FROM branches b
        JOIN invoices i ON i.branch_id = b.id
        WHERE i.due_on >= %(start)s
          AND i.due_on < %(end)s
          AND i.paid_on IS NULL
        GROUP BY b.code
        ORDER BY amount DESC, b.code
        """,
        {"start": start, "end": end},
    ).fetchall()


def cash_flow(conn: psycopg.Connection, month: str) -> dict:
    """Money received and spent in a month as {cash_in, cash_out, net}, zero when empty.

    An invoice counts on the day it was paid, not the day it was issued.
    """
    start, end = month_range(month)
    cash_in = conn.execute(
        """
        SELECT coalesce(sum(i.amount), 0)::bigint AS cash_in
        FROM invoices i
        WHERE i.paid_on >= %(start)s
          AND i.paid_on < %(end)s
        """,
        {"start": start, "end": end},
    ).fetchone()["cash_in"]
    cash_out = conn.execute(
        """
        SELECT coalesce(sum(e.amount), 0)::bigint AS cash_out
        FROM expenses e
        WHERE e.spent_on >= %(start)s
          AND e.spent_on < %(end)s
        """,
        {"start": start, "end": end},
    ).fetchone()["cash_out"]
    return {"cash_in": cash_in, "cash_out": cash_out, "net": cash_in - cash_out}
