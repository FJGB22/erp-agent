import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

SCHEMA_FILE = Path(__file__).resolve().parents[2] / "sql" / "schema.sql"


def database_url(name: str = "DATABASE_URL") -> str:
    load_dotenv()
    url = os.environ.get(name)
    if not url:
        raise RuntimeError(f"{name} is not set. Copy .env.example to .env and fill it in.")
    return url


def connect(url: str, *, read_only: bool = True) -> psycopg.Connection:
    # Read-only by default: a language model will choose which query runs, so a write
    # has to be asked for explicitly.
    conn = psycopg.connect(url, row_factory=dict_row)
    conn.read_only = read_only
    return conn


def create_schema(conn: psycopg.Connection) -> None:
    conn.execute(SCHEMA_FILE.read_text(encoding="utf-8"))
