
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB_DIR = BASE_DIR / "data" / "database"
DB_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = DB_DIR / "automation.db"


def get_connection():
    return sqlite3.connect(DB_PATH)


def initialize_database():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS contacts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT,
                phone TEXT NOT NULL UNIQUE,
                status TEXT DEFAULT 'IMPORTED',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)


def save_contacts(contacts):
    inserted = 0
    duplicates = 0

    with get_connection() as conn:
        for contact in contacts:
            cursor = conn.execute("""
                INSERT OR IGNORE INTO contacts (name, phone)
                VALUES (?, ?)
            """, (contact["name"], contact["phone"]))

            if cursor.rowcount == 1:
                inserted += 1
            else:
                duplicates += 1

    return {
        "inserted": inserted,
        "duplicates": duplicates
    }


def get_all_contacts():
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT id, name, phone, status
            FROM contacts
            ORDER BY id
        """).fetchall()

    return rows


def get_contact_count():
    with get_connection() as conn:
        return conn.execute(
            "SELECT COUNT(*) FROM contacts"
        ).fetchone()[0]
