"""
Read-only access to the demo SQLite database.

Security note (a good interview talking point): the LLM writes the SQL that
runs here, so we treat it like untrusted input. Two layers of defence:

1. We only accept single SELECT statements (checked below).
2. The connection itself is opened in SQLite's read-only mode, so even if a
   clever prompt sneaked a write past the check, the database would refuse it.

For a real system you would go further (dedicated read replica, row limits,
per-user permissions), but the layered idea is the same.
"""

import sqlite3

from app import config

# Given to the agent so the LLM knows what it can query and how.
SCHEMA_DESCRIPTION = """\
Table: employees
Columns:
  id          INTEGER  primary key
  name        TEXT     e.g. 'Lena Kowalski'
  role        TEXT     e.g. 'Senior Backend Engineer'
  department  TEXT     one of: Executive, Engineering, Product, Sales,
                       Customer Success, Finance, People
  location    TEXT     'London' or 'Manchester'
  start_date  TEXT     ISO date, e.g. '2023-05-02'
  salary_band TEXT     'E1','E2' (executives) or 'L3','L4','L5'
"""

MAX_ROWS = 50  # never dump unbounded results into the LLM's context


def run_readonly_query(sql: str) -> str:
    """Execute a single SELECT statement and return the results as text."""
    cleaned = sql.strip().rstrip(";")

    # Layer 1: only a single SELECT statement is allowed.
    if not cleaned.lower().startswith("select"):
        return "ERROR: only SELECT queries are allowed."
    if ";" in cleaned:
        return "ERROR: only a single statement is allowed."

    # Layer 2: open the database file in read-only mode.
    uri = f"file:{config.SQLITE_PATH}?mode=ro"
    try:
        conn = sqlite3.connect(uri, uri=True)
    except sqlite3.OperationalError:
        return ("ERROR: database not found. "
                "Run 'python scripts/seed_db.py' first.")

    try:
        cursor = conn.execute(cleaned)
        columns = [d[0] for d in cursor.description]
        rows = cursor.fetchmany(MAX_ROWS)
    except sqlite3.Error as exc:
        # Feed the error back to the agent with a nudge — LLMs frequently
        # write a broken query first and fix it when told what went wrong.
        return (f"ERROR: {exc}. Rewrite and retry with a COMPLETE single "
                f"SELECT statement, e.g. "
                f"SELECT COUNT(*) FROM employees WHERE department = 'Sales'")
    finally:
        conn.close()

    if not rows:
        return "Query returned no rows."

    # Simple pipe-separated table — compact and easy for the LLM to read.
    lines = [" | ".join(columns)]
    lines += [" | ".join(str(v) for v in row) for row in rows]
    if len(rows) == MAX_ROWS:
        lines.append(f"(truncated at {MAX_ROWS} rows)")
    return "\n".join(lines)
