from datetime import date

import pytest

from erp_agent.queries import (
    cash_flow,
    expected_receipts,
    month_range,
    out_of_stock,
    sales_by_branch,
    top_expenses,
)


def test_month_range_crosses_the_year():
    assert month_range("2026-12") == (date(2026, 12, 1), date(2027, 1, 1))


@pytest.mark.parametrize("bad", ["2026-13", "November", "", "2026-11-05"])
def test_month_range_rejects_anything_else(bad):
    with pytest.raises(ValueError, match="2026-11"):
        month_range(bad)


def test_sales_by_branch_includes_month_edges_and_empty_branches(erp):
    assert sales_by_branch(erp, "2026-11") == [
        {"branch": "SBY", "invoice_count": 1, "sales": 400},
        {"branch": "JKT", "invoice_count": 2, "sales": 350},
        {"branch": "MDN", "invoice_count": 0, "sales": 0},
    ]


def test_out_of_stock_lists_every_branch(erp):
    assert out_of_stock(erp) == [
        {"branch": "JKT", "sku": "A-1", "product": "Oil Filter"},
        {"branch": "MDN", "sku": "A-1", "product": "Oil Filter"},
        {"branch": "MDN", "sku": "B-1", "product": "Fan Belt"},
        {"branch": "SBY", "sku": "B-1", "product": "Fan Belt"},
    ]


def test_out_of_stock_for_one_branch(erp):
    assert out_of_stock(erp, "JKT") == [{"branch": "JKT", "sku": "A-1", "product": "Oil Filter"}]


def test_out_of_stock_treats_input_as_a_value_not_sql(erp):
    assert out_of_stock(erp, "x' OR '1'='1") == []


def test_top_expenses_sums_across_branches_and_breaks_ties_by_name(erp):
    assert top_expenses(erp, "2026-11") == [
        {"department": "Logistics", "total": 90},
        {"department": "HR", "total": 45},
        {"department": "IT", "total": 45},
    ]


def test_top_expenses_respects_limit(erp):
    assert top_expenses(erp, "2026-11", limit=1) == [{"department": "Logistics", "total": 90}]


def test_expected_receipts_counts_only_unpaid_invoices_due_that_month(erp):
    assert expected_receipts(erp, "2026-12") == [
        {"branch": "JKT", "invoice_count": 2, "amount": 280},
        {"branch": "MDN", "invoice_count": 1, "amount": 70},
    ]


def test_cash_flow_uses_the_payment_date(erp):
    assert cash_flow(erp, "2026-11") == {"cash_in": 100, "cash_out": 180, "net": -80}


def test_cash_flow_in_an_empty_month_is_zero(erp):
    assert cash_flow(erp, "2025-01") == {"cash_in": 0, "cash_out": 0, "net": 0}
