"""QuoteGuard AI - database layer (SQLite)."""

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATABASE_NAME = "quoteguard.db"
DATABASE_PATH = BASE_DIR / DATABASE_NAME

TRADES = ["plumber", "electrician"]
SCHEMA_VERSION = 2


# ---------------------------------------------------------------------------
# Connections
# ---------------------------------------------------------------------------

def connect_db():
    """Open a connection with named columns and foreign keys enforced.

    Rows behave like tuples (so ``a, b = row`` and ``row[0]`` still work) but
    can also be read by column name, e.g. ``row["unit_price"]``.
    """
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


@contextmanager
def db_session():
    """Commit on success, roll back on error, always close the connection."""
    connection = connect_db()
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


# ---------------------------------------------------------------------------
# Schema creation and migration
# ---------------------------------------------------------------------------

_TABLES = [
    """
    CREATE TABLE IF NOT EXISTS contractor_settings (
        id INTEGER PRIMARY KEY,
        trade TEXT NOT NULL,
        profit_margin REAL DEFAULT 20
            CHECK (profit_margin >= 0 AND profit_margin < 100)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        trade TEXT NOT NULL,
        name TEXT NOT NULL,
        item_type TEXT NOT NULL,
        unit TEXT NOT NULL,
        unit_price REAL NOT NULL CHECK (unit_price >= 0)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS workers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        hourly_rate REAL NOT NULL CHECK (hourly_rate >= 0)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS jobs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        trade TEXT NOT NULL,
        description TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS job_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        job_id INTEGER NOT NULL,
        item_id INTEGER NOT NULL,
        quantity REAL NOT NULL CHECK (quantity > 0),
        unit_price REAL NOT NULL CHECK (unit_price >= 0),
        item_name TEXT,
        item_unit TEXT,
        FOREIGN KEY (job_id) REFERENCES jobs(id),
        FOREIGN KEY (item_id) REFERENCES items(id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS job_labour (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        job_id INTEGER NOT NULL,
        worker_id INTEGER NOT NULL,
        hours_worked REAL NOT NULL CHECK (hours_worked > 0),
        hourly_rate REAL NOT NULL CHECK (hourly_rate >= 0),
        FOREIGN KEY (job_id) REFERENCES jobs(id),
        FOREIGN KEY (worker_id) REFERENCES workers(id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS job_expenses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        job_id INTEGER NOT NULL,
        description TEXT NOT NULL,
        amount REAL NOT NULL CHECK (amount >= 0),
        FOREIGN KEY (job_id) REFERENCES jobs(id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS quotes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        job_id INTEGER UNIQUE NOT NULL,
        total_cost REAL NOT NULL,
        profit_margin REAL NOT NULL,
        selling_price REAL NOT NULL,
        gross_profit REAL NOT NULL,
        gross_margin REAL NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        company TEXT,
        client TEXT,
        client_address TEXT,
        contact TEXT,
        validity TEXT,
        FOREIGN KEY (job_id) REFERENCES jobs(id)
    )
    """,
]

# Columns added after the first version of the app. Databases created by the
# old code get them added automatically.
_NEW_COLUMNS = [
    ("quotes", "company", "TEXT"),
    ("quotes", "client", "TEXT"),
    ("quotes", "client_address", "TEXT"),
    ("quotes", "contact", "TEXT"),
    ("quotes", "validity", "TEXT"),
    ("job_items", "item_name", "TEXT"),
    ("job_items", "item_unit", "TEXT"),
]


def _column_names(connection, table):
    return {row["name"] for row in connection.execute(f"PRAGMA table_info({table})")}


def init_db():
    """Create any missing tables and bring older databases up to date.

    Safe to call as often as you like.
    """
    connection = connect_db()
    try:
        for statement in _TABLES:
            connection.execute(statement)

        for table, column, definition in _NEW_COLUMNS:
            if column not in _column_names(connection, table):
                connection.execute(
                    f"ALTER TABLE {table} ADD COLUMN {column} {definition}"
                )

        # Keep the item name and unit on each job line, so old quotations
        # still read correctly if a catalogue item is later renamed.
        connection.execute("""
            UPDATE job_items
            SET item_name = (SELECT name FROM items WHERE items.id = job_items.item_id),
                item_unit = (SELECT unit FROM items WHERE items.id = job_items.item_id)
            WHERE item_name IS NULL
        """)

        # One catalogue entry per trade/name/type. If an older database already
        # contains duplicates the index is skipped rather than failing.
        try:
            connection.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS idx_items_unique
                ON items (trade, name, item_type)
            """)
        except sqlite3.IntegrityError:
            pass

        connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        connection.commit()
    finally:
        connection.close()


def create_tables():
    """Kept so older scripts that call create_tables() keep working."""
    init_db()


# ---------------------------------------------------------------------------
# Validation and formatting helpers
# ---------------------------------------------------------------------------

def validate_margin(profit_margin):
    try:
        margin = float(profit_margin)
    except (TypeError, ValueError):
        raise ValueError("Profit margin must be a number.")
    if not 0 <= margin < 100:
        raise ValueError("Profit margin must be at least 0% and below 100%.")
    return margin


def format_timestamp(value, with_time=True):
    """Turn a stored timestamp such as '2026-11-25 18:55:00' into '25 Nov 2026, 18:55'."""
    if not value:
        return ""
    text = str(value)
    for pattern in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            parsed = datetime.strptime(text, pattern)
        except ValueError:
            continue
        label = f"{parsed.day} {parsed:%b %Y}"
        if with_time and pattern != "%Y-%m-%d":
            label += f", {parsed:%H:%M}"
        return label
    return text


# ---------------------------------------------------------------------------
# Contractor settings
# ---------------------------------------------------------------------------

def save_contractor_settings(trade, profit_margin):
    """Save a new target margin for a trade (older values are kept as history)."""
    trade = (trade or "").strip().lower()
    if not trade:
        raise ValueError("A trade is required.")
    margin = validate_margin(profit_margin)

    with db_session() as connection:
        connection.execute(
            "INSERT INTO contractor_settings (trade, profit_margin) VALUES (?, ?)",
            (trade, margin),
        )


def get_profit_margin(trade):
    """Latest target margin for this trade, or None if it has not been set."""
    with db_session() as connection:
        row = connection.execute("""
            SELECT profit_margin
            FROM contractor_settings
            WHERE LOWER(trade) = LOWER(?)
            ORDER BY id DESC
            LIMIT 1
        """, (trade,)).fetchone()
    return row[0] if row else None


def get_profit_margins():
    """{trade: latest margin or None} for every trade."""
    return {trade: get_profit_margin(trade) for trade in TRADES}


# ---------------------------------------------------------------------------
# Catalogue
# ---------------------------------------------------------------------------

def add_item(trade, name, item_type, unit, unit_price):
    name = (name or "").strip()
    if not name:
        raise ValueError("Item name is required.")
    if unit_price is None or unit_price < 0:
        raise ValueError("Unit price cannot be negative.")

    with db_session() as connection:
        existing = connection.execute("""
            SELECT id FROM items
            WHERE trade = ? AND name = ? AND item_type = ?
        """, (trade, name, item_type)).fetchone()

        if existing:
            connection.execute(
                "UPDATE items SET unit = ?, unit_price = ? WHERE id = ?",
                (unit, unit_price, existing["id"]),
            )
        else:
            connection.execute("""
                INSERT INTO items (trade, name, item_type, unit, unit_price)
                VALUES (?, ?, ?, ?, ?)
            """, (trade, name, item_type, unit, unit_price))


def add_worker(name, hourly_rate):
    name = (name or "").strip()
    if not name:
        raise ValueError("Worker name is required.")
    if hourly_rate is None or hourly_rate <= 0:
        raise ValueError("Hourly rate must be greater than zero.")

    with db_session() as connection:
        connection.execute(
            "INSERT INTO workers (name, hourly_rate) VALUES (?, ?)",
            (name, hourly_rate),
        )


def get_items(trade):
    with db_session() as connection:
        return connection.execute("""
            SELECT id, name, item_type, unit, unit_price
            FROM items
            WHERE trade = ?
            ORDER BY name
        """, (trade,)).fetchall()


def get_materials(trade):
    with db_session() as connection:
        return connection.execute("""
            SELECT id, name, unit, unit_price
            FROM items
            WHERE trade = ? AND item_type = 'material'
            ORDER BY name
        """, (trade,)).fetchall()


def get_workers():
    with db_session() as connection:
        return connection.execute("""
            SELECT id, name, hourly_rate
            FROM workers
            ORDER BY name
        """).fetchall()


def get_ai_context(trade):
    with db_session() as connection:
        materials = connection.execute("""
            SELECT name, unit, unit_price
            FROM items
            WHERE trade = ? AND item_type = 'material'
            ORDER BY name
        """, (trade,)).fetchall()

        workers = connection.execute("""
            SELECT name, hourly_rate
            FROM workers
            ORDER BY name
        """).fetchall()

    return {
        "trade": trade,
        "materials": [tuple(row) for row in materials],
        "workers": [tuple(row) for row in workers],
        "profit_margin": get_profit_margin(trade),
    }


# ---------------------------------------------------------------------------
# Jobs
# ---------------------------------------------------------------------------

def save_job(trade, description, selected_materials, selected_workers,
             equipment_cost, fuel_cost, other_expenses):
    """Save a job with its materials, labour and expenses. Returns the job id.

    Raises ValueError (and saves nothing) if the job is not valid.
    """
    trade = (trade or "").strip()
    description = (description or "").strip()

    if not trade:
        raise ValueError("A trade is required.")
    if not description:
        raise ValueError("Please enter a job description.")

    expenses = [
        ("Equipment Usage", equipment_cost or 0),
        ("Fuel and Travel", fuel_cost or 0),
        ("Other Expenses", other_expenses or 0),
    ]

    total_cost = 0.0

    for material in selected_materials:
        if material["quantity"] <= 0:
            raise ValueError("Material quantities must be greater than zero.")
        total_cost += material["quantity"] * material["unit_price"]

    for worker in selected_workers:
        if worker["hours"] <= 0:
            raise ValueError(
                f"Hours for {worker.get('name', 'a worker')} must be greater than zero."
            )
        total_cost += worker["hours"] * worker["hourly_rate"]

    for _, amount in expenses:
        if amount < 0:
            raise ValueError("Expenses cannot be negative.")
        total_cost += amount

    if total_cost <= 0:
        raise ValueError(
            "This job has no cost yet. Add at least one material, worker "
            "or expense with a price above zero."
        )

    with db_session() as connection:
        cursor = connection.execute(
            "INSERT INTO jobs (trade, description) VALUES (?, ?)",
            (trade, description),
        )
        job_id = cursor.lastrowid

        for material in selected_materials:
            item = connection.execute(
                "SELECT name, unit FROM items WHERE id = ?",
                (material["item_id"],),
            ).fetchone()
            if item is None:
                raise ValueError("A selected material no longer exists in the catalogue.")

            connection.execute("""
                INSERT INTO job_items
                    (job_id, item_id, quantity, unit_price, item_name, item_unit)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                job_id,
                material["item_id"],
                material["quantity"],
                material["unit_price"],
                item["name"],
                item["unit"],
            ))

        for worker in selected_workers:
            connection.execute("""
                INSERT INTO job_labour
                    (job_id, worker_id, hours_worked, hourly_rate)
                VALUES (?, ?, ?, ?)
            """, (
                job_id,
                worker["worker_id"],
                worker["hours"],
                worker["hourly_rate"],
            ))

        for expense_description, amount in expenses:
            if amount > 0:
                connection.execute("""
                    INSERT INTO job_expenses (job_id, description, amount)
                    VALUES (?, ?, ?)
                """, (job_id, expense_description, amount))

    return job_id


# ---------------------------------------------------------------------------
# Quotes
# ---------------------------------------------------------------------------

def get_quote_details(job_id):
    """Stored customer details for a job's quotation, or None if no quote exists."""
    with db_session() as connection:
        row = connection.execute("""
            SELECT id, company, client, client_address, contact, validity
            FROM quotes
            WHERE job_id = ?
        """, (job_id,)).fetchone()
    return dict(row) if row else None


if __name__ == "__main__":
    init_db()
    print("QuoteGuard database is ready.")