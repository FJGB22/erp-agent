"""Stage 3, first half."""

import pytest

from erp_agent.tools import TOOLS, Tool, declarations, run_tool


@pytest.fixture
def fake_tools(monkeypatch):
    def echo(conn, month):
        return [{"month": month}]

    def reject(conn):
        raise ValueError("month must look like 2026-11")

    def broken(conn):
        return conn.execute("SELECT 1 / 0").fetchall()

    monkeypatch.setattr(
        "erp_agent.tools.TOOLS",
        {
            name: Tool(fn, name)
            for name, fn in [("echo", echo), ("reject", reject), ("bad", broken)]
        },
    )


def test_all_five_questions_are_offered():
    assert set(TOOLS) == {
        "sales_by_branch",
        "out_of_stock",
        "top_expenses",
        "expected_receipts",
        "cash_flow",
    }


def test_declared_arguments_match_the_functions():
    for name, tool in TOOLS.items():
        code = tool.function.__code__
        accepted = set(code.co_varnames[1 : code.co_argcount])
        assert set(tool.properties) == accepted, name
        assert len(tool.function.__defaults__ or ()) == len(accepted) - len(tool.required), name


def test_every_tool_and_argument_is_described():
    for declaration in declarations():
        assert len(declaration.description) > 20, declaration.name
        for prop in declaration.parameters_json_schema["properties"].values():
            assert prop["description"]


def test_run_tool_returns_the_output(conn, fake_tools):
    assert run_tool(conn, "echo", {"month": "2026-11"}) == {"output": [{"month": "2026-11"}]}


def test_run_tool_refuses_a_name_it_does_not_know(conn, fake_tools):
    assert "drop_tables" in run_tool(conn, "drop_tables", {})["error"]


@pytest.mark.parametrize("args", [{}, {"month": "2026-11", "extra": 1}])
def test_run_tool_reports_wrong_arguments(conn, fake_tools, args):
    assert run_tool(conn, "echo", args)["error"]


def test_run_tool_passes_on_the_reason(conn, fake_tools):
    assert run_tool(conn, "reject", {}) == {"error": "month must look like 2026-11"}


def test_a_failed_query_does_not_break_the_next_one(conn, fake_tools):
    conn.execute("SELECT 1")
    assert "error" in run_tool(conn, "bad", {})
    assert conn.execute("SELECT 1 AS n").fetchone() == {"n": 1}
