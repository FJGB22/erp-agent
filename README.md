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
- Amounts in the answer are compared with the query results. Any that no query returned are shown
  with a warning.
- The loop has a step limit.

## Evaluation

    python -m erp_agent.evaluate

Asks the real model seven questions, including two it must refuse. It checks which functions the
model called and with what arguments, and that every amount in the answer came from a query.

Results with gemini-3.5-flash-lite on 29 December 2026:

| Runs | Passed | Amounts not from a query |
|---|---|---|
| First run | 6 of 7 | 0 of 15 |
| After changing one tool description and the prompt, two runs | 7 of 7 both times | 2 of 28 |
| After adding the amount check and "do not add up figures" to the prompt, two runs | 7 of 7 both times | 0 of 26 |

The 2 of 28 were totals the model had added up itself. They were correct, but nothing noticed that no
query had returned them, which is why the check exists. Run on those saved answers, it flags exactly
those two.

Seven questions are a small set, and the changes targeted what had failed, so this shows the approach
works rather than how often it is right.

Known limits: numbers under five digits without separators, such as invoice counts, are not checked,
and a correct amount attached to the wrong branch is not noticed.
