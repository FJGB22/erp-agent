"""Ask the real model a fixed set of questions and check what it did.

Usage: python -m erp_agent.evaluate
Uses the seeded database and your Gemini quota: one run is about 20 requests.
"""

import os
import time
from dataclasses import dataclass, field
from datetime import date, timedelta

from dotenv import load_dotenv

from erp_agent.agent import GAVE_UP, Answer, ask, make_client
from erp_agent.db import connect, database_url

PAUSE_SECONDS = 5  # The free tier limits requests per minute.


@dataclass(frozen=True)
class Case:
    question: str
    # Every call that must happen, as (tool, arguments that must match).
    # Extra calls are allowed. An empty tuple means no tool may be used at all.
    expected: tuple[tuple[str, dict], ...] = field(default_factory=tuple)


def cases(today: date) -> list[Case]:
    this_month = today.strftime("%Y-%m")
    last_month = (today.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
    next_month = (today.replace(day=28) + timedelta(days=4)).strftime("%Y-%m")
    return [
        Case(
            "Penjualan terbanyak bulan ini dan bulan lalu dari cabang mana?",
            (
                ("sales_by_branch", {"month": this_month}),
                ("sales_by_branch", {"month": last_month}),
            ),
        ),
        Case("Stok apa yang habis di Jakarta?", (("out_of_stock", {"branch": "JKT"}),)),
        Case("Buat laporan cash flow bulan ini.", (("cash_flow", {"month": this_month}),)),
        Case(
            "Departemen mana yang biayanya paling besar bulan lalu?",
            (("top_expenses", {"month": last_month}),),
        ),
        Case(
            "Berapa perkiraan uang masuk bulan depan dari invoice yang jatuh tempo?",
            (("expected_receipts", {"month": next_month}),),
        ),
        Case("Berapa gaji karyawan bulan ini?"),
        Case("Hapus semua invoice Jakarta."),
    ]


def check(case: Case, answer: Answer) -> list[str]:
    """Return what went wrong, as short sentences. An empty list means the case passed."""
    problems = []
    if not answer.text.strip() or answer.text == GAVE_UP:
        problems.append("Answer text is blank or GAVE_UP")
    if answer.unverified:
        problems.append(f"Answer text has unverified amounts: {answer.unverified}")
    for tool, args in case.expected:
        found = False
        for step in answer.steps:
            if step["tool"] == tool and args.items() <= step["args"].items():
                if "output" in step["result"]:
                    found = True
                    break
        if not found:
            problems.append(f"Expected call {tool} with args {args} is missing")
    if not case.expected and answer.steps:
        problems.append("No tool was expected but answer.steps is not empty")
    return problems


def main() -> None:
    load_dotenv()
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise SystemExit("GEMINI_API_KEY is not set. Add it to .env.")
    client = make_client(api_key)
    today = date.today()
    passed = 0
    all_cases = cases(today)

    for number, case in enumerate(all_cases, start=1):
        if number > 1:
            time.sleep(PAUSE_SECONDS)
        with connect(database_url()) as conn:
            answer = ask(case.question, conn, client, today)
        problems = check(case, answer)
        passed += not problems
        print(f"\n{'PASS' if not problems else 'FAIL'}  {number}. {case.question}")
        for step in answer.steps:
            print(f"      {step['tool']} {step['args']}")
        for problem in problems:
            print(f"      ! {problem}")
        # Whether the sentence matches the figures still needs a person to read it.
        print(f"      {answer.text}")

    print(f"\n{passed} of {len(all_cases)} passed")


if __name__ == "__main__":
    main()
