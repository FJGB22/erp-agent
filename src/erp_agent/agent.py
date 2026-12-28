"""Answer a question by letting Gemini choose tools until it can reply.

Try it: python -m erp_agent.agent "Which branch sold the most this month?"
"""

import os
import sys
from dataclasses import dataclass, field
from datetime import date

import psycopg
from dotenv import load_dotenv
from google import genai
from google.genai import types

from erp_agent.db import connect, database_url
from erp_agent.figures import unverified_amounts
from erp_agent.tools import declarations, run_tool

MODEL = "gemini-3.5-flash-lite"
MAX_STEPS = 5
GAVE_UP = "I could not finish answering this within the allowed number of steps."

SYSTEM_PROMPT = """You answer questions about a company's ERP data. Today is {today}.
Use the tools for every figure. Never estimate, remember or invent a number.
Do not add up figures yourself; report only figures that a tool returned.
If no tool can answer the question, say so and list what you can answer.
If a tool returns an error, correct the arguments or explain the problem.
You can only read data. If asked to change something, say that you cannot.
Amounts are in Indonesian rupiah. State which month each figure is for.
Reply briefly, in the language of the question. Use plain text without Markdown."""


@dataclass
class Answer:
    text: str
    # Every tool call with its arguments and result, so a person can check the answer.
    steps: list[dict] = field(default_factory=list)
    # Amounts in the text that no tool returned, as written, in order, each one once.
    unverified: list[str] = field(default_factory=list)


def make_client(api_key: str) -> genai.Client:
    return genai.Client(api_key=api_key)


def make_config(today: date) -> types.GenerateContentConfig:
    return types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT.format(today=today.isoformat()),
        tools=[types.Tool(function_declarations=declarations())],
        # The loop is written out below, so each call can be checked, logged and limited.
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
    )


def tool_response(call: types.FunctionCall, output: dict) -> types.Part:
    # The id tells Gemini which call this answers when it made several at once.
    return types.Part.from_function_response(name=call.name, response=output, id=call.id)


def ask(question: str, conn: psycopg.Connection, client: genai.Client, today: date) -> Answer:
    contents = [types.Content(role="user", parts=[types.Part(text=question)])]
    config = make_config(today)
    steps = []

    for _ in range(MAX_STEPS):
        response = client.models.generate_content(model=MODEL, contents=contents, config=config)
        if not response.function_calls:
            text = response.text or ""
            return Answer(text=text, steps=steps, unverified=unverified_amounts(text, steps))
        # Sent back unchanged: it carries the thought signature that Gemini checks.
        contents.append(response.candidates[0].content)
        parts = []
        for call in response.function_calls:
            output = run_tool(conn, call.name, call.args or {})
            steps.append({"tool": call.name, "args": call.args or {}, "result": output})
            parts.append(tool_response(call, output))
        contents.append(types.Content(role="user", parts=parts))
    return Answer(text=GAVE_UP, steps=steps, unverified=unverified_amounts(GAVE_UP, steps))


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit('Usage: python -m erp_agent.agent "your question"')
    load_dotenv()
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise SystemExit("GEMINI_API_KEY is not set. Add it to .env.")
    with connect(database_url()) as conn:
        answer = ask(sys.argv[1], conn, make_client(api_key), date.today())
    for step in answer.steps:
        print(f"[{step['tool']}] {step['args']} -> {step['result']}")
    print(answer.text)


if __name__ == "__main__":
    main()
