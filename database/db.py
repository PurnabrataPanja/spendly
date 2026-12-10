import datetime
import os
import sqlite3

from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "expense_tracker.db")

CATEGORIES = ["Food", "Transport", "Bills", "Health", "Entertainment", "Shopping", "Other"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS expenses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    amount REAL NOT NULL,
    category TEXT NOT NULL,
    date TEXT NOT NULL,
    description TEXT,
    created_at TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users(id)
);
"""


def get_db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def init_db():
    con = get_db()
    try:
        con.executescript(SCHEMA)
        con.commit()
    finally:
        con.close()


def _seed_dates(count):
    """Spread `count` dates evenly from the 1st of this month to today, inclusive."""
    today = datetime.date.today()
    span = today.day - 1
    return [
        today.replace(day=1 + round(index * span / (count - 1))).isoformat()
        for index in range(count)
    ]


def seed_db():
    init_db()

    con = get_db()
    try:
        if con.execute("SELECT COUNT(*) FROM users").fetchone()[0] > 0:
            return

        cursor = con.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            ("Demo User", "demo@spendly.com", generate_password_hash("demo123")),
        )
        user_id = cursor.lastrowid

        dates = _seed_dates(8)
        rows = [
            (user_id, 450.00, "Food", dates[0], "Groceries from BigBasket"),
            (user_id, 220.00, "Food", dates[1], "Lunch at office canteen"),
            (user_id, 180.00, "Transport", dates[2], "Metro card recharge"),
            (user_id, 1200.00, "Bills", dates[3], "Electricity bill"),
            (user_id, 650.00, "Health", dates[4], "Pharmacy medicines"),
            (user_id, 499.00, "Entertainment", dates[5], "Netflix subscription"),
            (user_id, 1499.00, "Shopping", dates[6], "New running shoes"),
            (user_id, 300.00, "Other", dates[7], "Gift for a friend"),
        ]
        con.executemany(
            "INSERT INTO expenses (user_id, amount, category, date, description) "
            "VALUES (?, ?, ?, ?, ?)",
            rows,
        )
        con.commit()
    finally:
        con.close()
