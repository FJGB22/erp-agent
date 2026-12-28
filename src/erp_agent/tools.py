"""What the language model is allowed to do, and nothing else."""

from collections.abc import Callable
from dataclasses import dataclass, field

import psycopg
from google.genai import types

from erp_agent import queries

MONTH = {"type": "string", "description": "Month as YYYY-MM, for example 2026-11"}


@dataclass(frozen=True)
class Tool:
    function: Callable
    description: str
    properties: dict = field(default_factory=dict)
    required: tuple[str, ...] = ()


TOOLS = {
    "sales_by_branch": Tool(
        function=queries.sales_by_branch,
        description=(
            "Invoiced sales and invoice count per branch for one month, highest first. "
            "An invoice counts when it is issued, paid or not. "
            "To compare two months, call it once per month."
        ),
        properties={"month": MONTH},
        required=("month",),
    ),
    "out_of_stock": Tool(
        function=queries.out_of_stock,
        description=(
            "Products with zero stock right now, for one branch or all of them. "
            "It has no history by month, and does not list products that are only running low."
        ),
        properties={
            "branch": {
                "type": "string",
                "description": (
                    "Branch code: JKT (Jakarta), SBY (Surabaya), MDN (Medan) or BPN (Balikpapan). "
                    "Leave it out for all branches."
                ),
            }
        },
    ),
    "top_expenses": Tool(
        function=queries.top_expenses,
        description=(
            "Departments that spent the most in one month, highest first, all branches together. "
            "It cannot split spending by branch or by type of cost. "
            "Do not call it for salaries, rent or any other single type of cost."
        ),
        properties={
            "month": MONTH,
            "limit": {
                "type": "integer",
                "description": "How many departments to return. The default is 5.",
            },
        },
        required=("month",),
    ),
    "expected_receipts": Tool(
        function=queries.expected_receipts,
        description=(
            "Invoices that are still unpaid and fall due in one month: count and total per branch. "
            "Use it to forecast money that has yet to come in. "
            "For money already received, use cash_flow."
        ),
        properties={"month": MONTH},
        required=("month",),
    ),
    "cash_flow": Tool(
        function=queries.cash_flow,
        description=(
            "Money actually received from paid invoices, money spent, and the difference, "
            "for one month. For invoices that are still unpaid, use expected_receipts."
        ),
        properties={"month": MONTH},
        required=("month",),
    ),
}


def declarations() -> list[types.FunctionDeclaration]:
    """TOOLS in the form Gemini expects."""
    return [
        types.FunctionDeclaration(
            name=name,
            description=tool.description,
            parameters_json_schema={
                "type": "object",
                "properties": tool.properties,
                "required": list(tool.required),
            },
        )
        for name, tool in TOOLS.items()
    ]


def run_tool(conn: psycopg.Connection, name: str, args: dict) -> dict:
    """Run one tool as {"output": ...}, or {"error": "..."} when the request was bad.

    The model reads the error and can correct itself, so bad requests never raise.
    """
    if name not in TOOLS:
        return {"error": f"Unknown tool {name}. Available tools: {', '.join(TOOLS)}"}
    tool = TOOLS[name]
    try:
        # A failed query would otherwise block every later one on this connection.
        with conn.transaction():
            return {"output": tool.function(conn, **args)}
    except (ValueError, TypeError, psycopg.Error) as error:
        return {"error": str(error)}
