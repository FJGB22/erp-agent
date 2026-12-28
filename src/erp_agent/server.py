"""Run the API and the web page on this computer: python -m erp_agent.server"""

import os
from datetime import date

from dotenv import load_dotenv
from werkzeug.serving import run_simple

from erp_agent import agent
from erp_agent.api import create_app
from erp_agent.db import connect, database_url
from erp_agent.web import combine, create_page_app


def main() -> None:
    load_dotenv()
    api_key = os.environ.get("API_KEY")
    if not api_key:
        raise SystemExit("API_KEY is not set. Add it to .env.")

    ask = None
    if gemini_key := os.environ.get("GEMINI_API_KEY"):
        client = agent.make_client(gemini_key)

        def ask(question, conn):
            return agent.ask(question, conn, client, date.today())

    api = create_app(lambda: connect(database_url()), api_key, ask)
    print("Open http://127.0.0.1:5000")
    run_simple("127.0.0.1", 5000, combine(api, create_page_app()))


if __name__ == "__main__":
    main()
