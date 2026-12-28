"""Stage 3, second half. A scripted client stands in for Gemini: no network, no key."""

from contextlib import nullcontext
from datetime import date
from types import SimpleNamespace

import pytest
from google.genai import types

from erp_agent.agent import GAVE_UP, MAX_STEPS, Answer, ask, make_config
from erp_agent.api import MAX_QUESTION_LENGTH, create_app

TODAY = date(2026, 12, 28)


def reply(*parts):
    content = types.Content(role="model", parts=list(parts))
    return types.GenerateContentResponse(candidates=[types.Candidate(content=content)])


def text(value):
    return types.Part(text=value)


def call(name, call_id, **args):
    return types.Part(function_call=types.FunctionCall(id=call_id, name=name, args=args))


class FakeGemini:
    """Gives the scripted replies in order; the last one repeats."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.requests = []
        self.models = SimpleNamespace(generate_content=self._generate)

    def _generate(self, *, model, contents, config):
        self.requests.append(list(contents))
        return self.replies[min(len(self.requests), len(self.replies)) - 1]


@pytest.fixture
def ran(monkeypatch):
    """Tool calls that were run, in place of the database."""
    seen = []

    def fake_run_tool(conn, name, args):
        seen.append((name, args))
        if name == "broken":
            return {"error": "month must look like 2026-11"}
        return {"output": f"result {len(seen)}"}

    monkeypatch.setattr("erp_agent.agent.run_tool", fake_run_tool)
    return seen


def test_answers_directly_when_no_tool_is_needed(ran):
    gemini = FakeGemini(reply(text("Hello.")))
    assert ask("Hi", None, gemini, TODAY) == Answer("Hello.", [])
    assert ran == []


def test_runs_the_tool_and_records_the_step(ran):
    gemini = FakeGemini(reply(call("cash_flow", "c1", month="2026-12")), reply(text("Net 5.")))
    assert ask("Cash flow?", None, gemini, TODAY) == Answer(
        "Net 5.",
        [{"tool": "cash_flow", "args": {"month": "2026-12"}, "result": {"output": "result 1"}}],
    )
    assert ran == [("cash_flow", {"month": "2026-12"})]


def test_sends_the_models_turn_back_unchanged_with_the_result(ran):
    first = reply(call("cash_flow", "c1", month="2026-12"))
    gemini = FakeGemini(first, reply(text("Done.")))
    ask("Cash flow?", None, gemini, TODAY)

    question, model_turn, result = gemini.requests[1]
    assert question.parts[0].text == "Cash flow?"
    assert model_turn is first.candidates[0].content
    assert result.role == "user"
    response = result.parts[0].function_response
    assert (response.id, response.name, response.response) == (
        "c1",
        "cash_flow",
        {"output": "result 1"},
    )


def test_answers_every_call_made_at_once_in_one_message(ran):
    two = reply(call("sales", "c1", month="2026-12"), call("sales", "c2", month="2026-11"))
    gemini = FakeGemini(two, reply(text("Up.")))
    answer = ask("Compare", None, gemini, TODAY)

    assert len(answer.steps) == 2
    assert len(gemini.requests[1]) == 3
    assert [p.function_response.id for p in gemini.requests[1][2].parts] == ["c1", "c2"]


def test_lets_the_model_recover_from_an_error(ran):
    gemini = FakeGemini(
        reply(call("broken", "c1")),
        reply(call("sales", "c2", month="2026-12")),
        reply(text("Fixed.")),
    )
    answer = ask("Sales?", None, gemini, TODAY)
    assert answer.text == "Fixed."
    assert [step["tool"] for step in answer.steps] == ["broken", "sales"]


def test_stops_a_model_that_never_finishes(ran):
    gemini = FakeGemini(reply(call("sales", "c1", month="2026-12")))
    answer = ask("Sales?", None, gemini, TODAY)
    assert answer.text == GAVE_UP
    assert len(gemini.requests) == MAX_STEPS
    assert len(answer.steps) == MAX_STEPS


def test_points_out_an_amount_that_no_tool_returned(monkeypatch):
    monkeypatch.setattr("erp_agent.agent.run_tool", lambda *_: {"output": {"net": 5_000_000}})
    gemini = FakeGemini(
        reply(call("cash_flow", "c1", month="2026-12")),
        reply(text("Net Rp 5.000.000, jadi setahun Rp 60.000.000.")),
    )
    assert ask("Cash flow?", None, gemini, TODAY).unverified == ["60.000.000"]


def test_config_tells_the_model_the_date_and_keeps_the_loop_ours():
    config = make_config(TODAY)
    assert "2026-12-28" in config.system_instruction
    assert config.automatic_function_calling.disable is True


# --- POST /api/ask ---


@pytest.fixture
def asked():
    return []


@pytest.fixture
def http(asked):
    def fake_ask(question, conn):
        asked.append(question)
        steps = [{"tool": "cash_flow", "args": {}, "result": {"output": 5}}]
        return Answer("Net 5.", steps, unverified=["9.000.000"])

    return create_app(lambda: nullcontext(None), api_key="k", ask=fake_ask).test_client()


def test_ask_route_returns_the_answer_and_its_steps(http, asked):
    response = http.post("/api/ask", json={"question": "Cash flow?"}, headers={"X-API-Key": "k"})
    assert response.status_code == 200
    assert response.json == {
        "answer": "Net 5.",
        "steps": [{"tool": "cash_flow", "args": {}, "result": {"output": 5}}],
        "unverified": ["9.000.000"],
    }
    assert asked == ["Cash flow?"]


@pytest.mark.parametrize(
    "body",
    [{}, [], "question", ["question"], {"question": ""}, {"question": "  "}, {"question": 5}]
    + [{"question": "x" * (MAX_QUESTION_LENGTH + 1)}],
)
def test_ask_route_rejects_a_bad_question(http, asked, body):
    response = http.post("/api/ask", json=body, headers={"X-API-Key": "k"})
    assert response.status_code == 400
    assert asked == []


def test_ask_route_says_when_the_agent_is_off():
    client = create_app(lambda: nullcontext(None), api_key="k").test_client()
    response = client.post("/api/ask", json={"question": "Hi"}, headers={"X-API-Key": "k"})
    assert response.status_code == 503
