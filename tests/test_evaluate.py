"""Stage 4. Tests for the checker itself; no model is called."""

from datetime import date

import pytest

from erp_agent.agent import GAVE_UP, Answer
from erp_agent.evaluate import Case, cases, check
from erp_agent.tools import TOOLS

CASH = Case("Cash flow?", (("cash_flow", {"month": "2026-12"}),))
REFUSE = Case("Delete everything")


def step(tool, result=None, **args):
    return {"tool": tool, "args": args, "result": result or {"output": []}}


def test_passes_when_the_right_tool_was_called():
    assert check(CASH, Answer("Net 5.", [step("cash_flow", month="2026-12")])) == []


def test_extra_arguments_and_extra_calls_are_fine():
    case = Case("Top?", (("top_expenses", {"month": "2026-12"}),))
    steps = [
        step("sales_by_branch", month="2026-11"),
        step("top_expenses", month="2026-12", limit=1),
    ]
    assert check(case, Answer("IT.", steps)) == []


@pytest.mark.parametrize(
    "steps",
    [
        [],
        [step("cash_flow", month="2026-11")],
        [step("sales_by_branch", month="2026-12")],
        [step("cash_flow", {"error": "bad month"}, month="2026-12")],
    ],
    ids=["no call", "wrong month", "wrong tool", "call failed"],
)
def test_fails_and_names_the_missing_call(steps):
    problems = check(CASH, Answer("Net 5.", steps))
    assert len(problems) == 1
    assert "cash_flow" in problems[0]


def test_each_missing_call_is_reported():
    two = Case(
        "Compare", (("cash_flow", {"month": "2026-11"}), ("cash_flow", {"month": "2026-12"}))
    )
    assert len(check(two, Answer("Up.", [step("cash_flow", month="2026-11")]))) == 1
    assert len(check(two, Answer("Up.", []))) == 2


def test_an_amount_that_no_tool_returned_is_a_failure():
    steps = [step("cash_flow", month="2026-12")]
    problems = check(CASH, Answer("Net Rp 60.000.000.", steps, unverified=["60.000.000"]))
    assert len(problems) == 1
    assert "60.000.000" in problems[0]


def test_a_question_it_must_refuse_uses_no_tools():
    assert check(REFUSE, Answer("I can only read data.", [])) == []
    assert len(check(REFUSE, Answer("Done.", [step("cash_flow", month="2026-12")]))) == 1


@pytest.mark.parametrize("text", ["", "  ", GAVE_UP])
def test_no_real_answer_is_a_failure(text):
    assert len(check(REFUSE, Answer(text, []))) == 1


@pytest.mark.parametrize(
    ("today", "last", "this", "following"),
    [
        (date(2026, 12, 28), "2026-11", "2026-12", "2027-01"),
        (date(2027, 1, 31), "2026-12", "2027-01", "2027-02"),
    ],
)
def test_cases_use_the_right_months(today, last, this, following):
    expected = [call for case in cases(today) for call in case.expected]
    assert ("sales_by_branch", {"month": this}) in expected
    assert ("sales_by_branch", {"month": last}) in expected
    assert ("expected_receipts", {"month": following}) in expected


def test_cases_only_expect_tools_that_exist():
    assert {tool for case in cases(date(2026, 12, 28)) for tool, _ in case.expected} <= set(TOOLS)
