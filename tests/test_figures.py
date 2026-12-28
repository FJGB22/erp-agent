"""Stage 5. Amounts in an answer must come from a tool result; no model is called."""

import pytest

from erp_agent.figures import amount_value, amounts_in, known_values, unverified_amounts

RECEIPTS = {
    "tool": "expected_receipts",
    "args": {"month": "2027-01"},
    "result": {
        "output": [
            {"branch": "JKT", "invoice_count": 24, "amount": 1_925_000_000},
            {"branch": "BPN", "invoice_count": 21, "amount": 1_284_000_000},
        ]
    },
}
CASH = {
    "tool": "cash_flow",
    "args": {"month": "2026-12"},
    "result": {"output": {"cash_in": 100_000_000, "cash_out": 180_000_000, "net": -80_000_000}},
}
FAILED = {"tool": "cash_flow", "args": {}, "result": {"error": "month must look like 2026-11"}}


# --- amounts_in: already written, so these pass from the start ---


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("JKT: Rp 1.925.000.000 (24 invoice)", ["1.925.000.000"]),
        ("IT spent Rp292,000,000.", ["292,000,000"]),
        ("Total 4370000000", ["4370000000"]),
        ("Sekitar Rp 1,9 miliar, atau 1.9 Billion", ["1,9 miliar", "1.9 Billion"]),
        ("Desember 2026, 2026-12, 28.12.2026, SKU FLT-001, 58 invoice", []),
    ],
)
def test_amounts_in_finds_amounts_and_skips_dates_and_counts(text, expected):
    assert amounts_in(text) == expected


# --- TODO 1 ---


@pytest.mark.parametrize("written", ["1.925.000.000", "1,925,000,000", "1925000000"])
def test_amount_value_ignores_the_style_of_separator(written):
    assert amount_value(written) == 1_925_000_000


@pytest.mark.parametrize("written", ["1,9 miliar", "300 juta", "2 Billion"])
def test_a_rounded_amount_has_no_exact_value(written):
    assert amount_value(written) is None


# --- TODO 2 ---


def test_known_values_reads_rows():
    assert known_values(RECEIPTS["result"]) == {24, 1_925_000_000, 21, 1_284_000_000}


def test_known_values_reads_a_single_record_and_drops_the_sign():
    assert known_values(CASH["result"]) == {100_000_000, 180_000_000, 80_000_000}


@pytest.mark.parametrize("empty", [FAILED["result"], {"output": []}, "12345", None])
def test_known_values_is_an_empty_set_when_there_are_no_numbers(empty):
    assert known_values(empty) == set()


# --- TODO 3 ---


def test_quoted_amounts_are_fine():
    text = "JKT: Rp 1.925.000.000 (24 invoice)\nBPN: Rp 1.284.000.000 (21 invoice)"
    assert unverified_amounts(text, [RECEIPTS]) == []


def test_a_total_the_model_added_up_itself_is_reported():
    text = "JKT: Rp 1.925.000.000, BPN: Rp 1.284.000.000. Total Rp 3.209.000.000."
    assert unverified_amounts(text, [RECEIPTS]) == ["3.209.000.000"]


def test_amounts_may_come_from_any_step():
    text = "Rp 1.925.000.000 akan masuk; selisih kas minus Rp 80.000.000."
    assert unverified_amounts(text, [FAILED, RECEIPTS, CASH]) == []


def test_a_rounded_amount_is_reported_because_it_cannot_be_checked():
    assert unverified_amounts("Sekitar Rp 1,9 miliar.", [RECEIPTS]) == ["1,9 miliar"]


def test_without_a_tool_call_every_amount_is_unverified():
    assert unverified_amounts("Penjualan Rp 5.000.000.", []) == ["5.000.000"]


def test_each_amount_is_reported_once_in_the_order_it_was_written():
    text = "Rp 9.000.000, Rp 7.000.000, lalu Rp 9.000.000 lagi."
    assert unverified_amounts(text, [CASH]) == ["9.000.000", "7.000.000"]
