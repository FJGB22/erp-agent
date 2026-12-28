"""The REST API. Each route turns a request into one call to queries.py."""

import hmac
from collections.abc import Callable
from contextlib import AbstractContextManager

import psycopg
from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

from erp_agent import queries

MAX_QUESTION_LENGTH = 500


def create_app(
    open_conn: Callable[[], AbstractContextManager[psycopg.Connection]],
    api_key: str,
    ask: Callable | None = None,
) -> Flask:
    app = Flask(__name__)
    # Flask sorts keys by name, which would shuffle the columns of every table on the page.
    app.json.sort_keys = False

    @app.before_request
    def require_api_key():
        if request.path == "/api/health":
            return None
        sent = request.headers.get("X-API-Key", "")
        if not hmac.compare_digest(sent.encode(), api_key.encode()):
            return jsonify(error="Unauthorized"), 401
        return None

    @app.errorhandler(ValueError)
    def bad_request(error):
        return jsonify(error=str(error)), 400

    @app.errorhandler(HTTPException)
    def http_error(error):
        # Flask answers with an HTML page by default; API clients expect JSON.
        return jsonify(error=error.description), error.code

    @app.get("/api/health")
    def health():
        return jsonify(status="ok")

    @app.get("/api/sales")
    def sales():
        month = request.args.get("month", "")
        with open_conn() as conn:
            return jsonify(queries.sales_by_branch(conn, month))

    @app.get("/api/out-of-stock")
    def out_of_stock():
        branch = request.args.get("branch")
        with open_conn() as conn:
            return jsonify(queries.out_of_stock(conn, branch))

    # limit is optional and must be a whole number from 1 to 50.
    @app.get("/api/expenses")
    def expenses():
        month = request.args.get("month", "")
        limit = request.args.get("limit", "5")
        if not limit.isdigit() or not 1 <= int(limit) <= 50:
            return jsonify(error="limit must be a whole number from 1 to 50"), 400
        with open_conn() as conn:
            return jsonify(queries.top_expenses(conn, month, int(limit)))

    @app.get("/api/receipts")
    def receipts():
        month = request.args.get("month", "")
        with open_conn() as conn:
            return jsonify(queries.expected_receipts(conn, month))

    @app.get("/api/cash-flow")
    def cash_flow():
        month = request.args.get("month", "")
        with open_conn() as conn:
            return jsonify(queries.cash_flow(conn, month))

    @app.post("/api/ask")
    def ask_question():
        if ask is None:
            return jsonify(error="GEMINI_API_KEY is not set on the server"), 503
        data = request.get_json()
        if not isinstance(data, dict) or "question" not in data:
            return jsonify(error="Invalid request body"), 400
        question = data["question"]
        if not isinstance(question, str) or not question.strip():
            return jsonify(error="Question must be a non-empty string"), 400
        if len(question) > MAX_QUESTION_LENGTH:
            return jsonify(error=f"Question must be at most {MAX_QUESTION_LENGTH} characters"), 400
        with open_conn() as conn:
            result = ask(question, conn)
        return jsonify(answer=result.text, steps=result.steps, unverified=result.unverified)

    return app
