"""
Create and seed the demo SQLite database (company.sqlite).

Run once before starting the API:

    python scripts/seed_db.py

This gives the agent's SQL tool something real to query: a small `employees`
table. Questions like "how many people work in Engineering?" or "who is the
newest hire?" can't be answered from policy documents — they need structured
data — which is exactly why the agent has two different tools.
"""

import sqlite3
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from app import config

EMPLOYEES = [
    # (name, role, department, location, start_date, salary_band)
    ("Priya Nair",      "CEO",                       "Executive",        "London",     "2018-02-01", "E1"),
    ("Tom Okafor",      "CTO",                       "Executive",        "London",     "2018-02-01", "E1"),
    ("Sarah Whitfield", "VP Engineering",            "Engineering",      "London",     "2019-06-17", "E2"),
    ("Daniel Rosen",    "VP Sales",                  "Sales",            "London",     "2020-01-13", "E2"),
    ("Amara Chen",      "VP Customer Success",       "Customer Success", "London",     "2020-09-01", "E2"),
    ("James Holt",      "Finance Director",          "Finance",          "London",     "2021-03-22", "E2"),
    ("Lena Kowalski",   "Senior Backend Engineer",   "Engineering",      "Manchester", "2021-11-08", "L5"),
    ("Marcus Boateng",  "Senior Frontend Engineer",  "Engineering",      "London",     "2022-04-04", "L5"),
    ("Ines Farrell",    "Data Engineer",             "Engineering",      "Manchester", "2023-01-16", "L4"),
    ("Yusuf Demir",     "Platform Engineer",         "Engineering",      "London",     "2023-07-03", "L4"),
    ("Grace Lindqvist", "Product Manager",           "Product",          "London",     "2022-10-10", "L5"),
    ("Oliver Tan",      "Product Designer",          "Product",          "London",     "2024-02-19", "L4"),
    ("Ruth Adeyemi",    "Account Executive",         "Sales",            "London",     "2023-05-02", "L4"),
    ("Pavel Novak",     "Customer Success Manager",  "Customer Success", "Manchester", "2024-06-24", "L4"),
    ("Holly Sanders",   "People Partner",            "People",           "London",     "2022-08-15", "L4"),
    ("Arjun Mehta",     "Support Engineer",          "Customer Success", "Manchester", "2025-09-29", "L3"),
]


def main() -> None:
    config.SQLITE_PATH.unlink(missing_ok=True)  # start fresh each run

    conn = sqlite3.connect(config.SQLITE_PATH)
    conn.execute(
        """
        CREATE TABLE employees (
            id          INTEGER PRIMARY KEY,
            name        TEXT NOT NULL,
            role        TEXT NOT NULL,
            department  TEXT NOT NULL,
            location    TEXT NOT NULL,
            start_date  TEXT NOT NULL,   -- ISO date, e.g. 2023-05-02
            salary_band TEXT NOT NULL    -- E1/E2 exec, L3-L5 individual bands
        )
        """
    )
    conn.executemany(
        "INSERT INTO employees (name, role, department, location, start_date, salary_band)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        EMPLOYEES,
    )
    conn.commit()
    count = conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0]
    conn.close()
    print(f"Created {config.SQLITE_PATH} with {count} employees")


if __name__ == "__main__":
    main()
