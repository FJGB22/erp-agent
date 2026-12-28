# ERP agent

Ask an ERP database questions in plain language. The language model only chooses which
query to run; the figures come from SQL.

**Status:** working locally, not deployed.

Built with PostgreSQL, Flask, the Gemini API and pytest.

All data is generated. The company, branches and customers are fictional.

![Two months compared, with the query results under the answer](demo/01-compare-two-months.png)

![A request to delete data is refused](demo/03-delete-refused.png)

## Questions it answers

| Question | Function |
|---|---|
| Which branches sold the most this month? | `sales_by_branch` |
| What is out of stock? | `out_of_stock` |
| Which departments spend the most? | `top_expenses` |
| What should come in from invoices due next month? | `expected_receipts` |
| What was the cash flow this month? | `cash_flow` |

## Run

Needs Python 3.11+ and PostgreSQL. First create the two databases, for example in psql:

    CREATE DATABASE erp_agent;
    CREATE DATABASE erp_agent_test;

Then:

    python -m venv .venv
    .venv\Scripts\activate            # Windows
    pip install -e ".[dev]"
    copy .env.example .env            # then fill in the password
    python -m pytest
    python -m erp_agent.seed

## API

    python -m erp_agent.server        # then open http://127.0.0.1:5000
    curl -H "X-API-Key: YOUR_KEY" "http://127.0.0.1:5000/api/sales?month=2026-12"

## How the agent stays honest

- The model picks from a fixed list of functions. It never writes SQL.
- Database connections are read-only.
- Every answer comes with the tool calls behind it, so the figures can be checked.
- The loop has a step limit.

## Evaluation

    python -m erp_agent.evaluate

Asks the real model seven questions, including two it must refuse, and checks which functions it
called and with what arguments.

Results with gemini-3.5-flash-lite on 29 December 2026: 6 of 7 at first, then 7 of 7 in two runs after
one tool description and the system prompt were changed. Seven questions are a small set, and the fix targeted the one
that failed, so this shows the approach works rather than how often it is right.

Known limit: the model once added up branch totals itself instead of quoting a query. The prompt now
tells it not to, but nothing enforces that.
