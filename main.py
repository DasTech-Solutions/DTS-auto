
import os
import sys
import re
import sqlite3
import logging
from pathlib import Path
from datetime import datetime

import pandas as pd

# ==========================================
# DTS WEB AUTOMATION
# Main Controller
# ==========================================

APP_NAME = "DTS WEB AUTOMATION"
VERSION = "1.1.0"

BASE_DIR = Path(__file__).resolve().parent

IMPORT_DIR = BASE_DIR / "imports"
REPORT_DIR = BASE_DIR / "reports"
LOG_DIR = BASE_DIR / "logs"

DB_PATH = BASE_DIR / "automation.db"

# Create required folders
for folder in [IMPORT_DIR, REPORT_DIR, LOG_DIR]:
    folder.mkdir(parents=True, exist_ok=True)


# ==========================================
# LOGGING
# ==========================================

logging.basicConfig(
    filename=LOG_DIR / "automation.log",
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    encoding="utf-8"
)


# ==========================================
# DATABASE CONNECTION
# ==========================================

def get_connection():
    connection = sqlite3.connect(DB_PATH)
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


# ==========================================
# DATABASE INITIALIZATION
# ==========================================

def initialize_database():

    with get_connection() as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT DEFAULT '',
                phone TEXT NOT NULL UNIQUE,
                status TEXT DEFAULT 'IMPORTED',
                consent_confirmed INTEGER DEFAULT 0,
                created_at TEXT,
                updated_at TEXT
            )
        """)

        # Safe migration for an older database
        columns = {
            row[1]
            for row in connection.execute(
                "PRAGMA table_info(tasks)"
            ).fetchall()
        }

        if "name" not in columns:
            connection.execute(
                "ALTER TABLE tasks ADD COLUMN name TEXT DEFAULT ''"
            )

        if "consent_confirmed" not in columns:
            connection.execute(
                "ALTER TABLE tasks ADD COLUMN consent_confirmed INTEGER DEFAULT 0"
            )

    logging.info("Database initialized")


# ==========================================
# PHONE NUMBER NORMALIZATION
# ==========================================

def normalize_phone(value):

    if pd.isna(value):
        return ""

    phone = re.sub(r"\D", "", str(value))

    # Remove India country code
    if len(phone) == 12 and phone.startswith("91"):
        phone = phone[2:]

    # Remove leading zero
    elif len(phone) == 11 and phone.startswith("0"):
        phone = phone[1:]

    if len(phone) != 10:
        return ""

    return phone


# ==========================================
# COLUMN DETECTION
# ==========================================

def find_column(columns, possible_names):

    normalized = {
        str(column).strip().lower(): column
        for column in columns
    }

    for name in possible_names:
        if name in normalized:
            return normalized[name]

    return None


# ==========================================
# SELECT FILE
# ==========================================

def select_file():

    print("\nSelect CSV / Excel file")

    try:
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)

        file_path = filedialog.askopenfilename(
            title="Select Contact File",
            filetypes=[
                ("Supported Files", "*.csv *.xlsx *.xls"),
                ("CSV Files", "*.csv"),
                ("Excel Files", "*.xlsx *.xls"),
                ("All Files", "*.*")
            ]
        )

        root.destroy()

        if file_path:
            return file_path

    except Exception as error:
        logging.warning("File picker unavailable: %s", error)

    print("\nFile picker unavailable.")
    return input("Enter full file path: ").strip().strip('"')


# ==========================================
# READ CSV / EXCEL
# ==========================================

def read_contact_file(file_path):

    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError("File not found.")

    extension = path.suffix.lower()

    if extension == ".csv":
        try:
            df = pd.read_csv(
                path,
                dtype=str,
                encoding="utf-8-sig"
            )
        except UnicodeDecodeError:
            df = pd.read_csv(
                path,
                dtype=str,
                encoding="latin-1"
            )

    elif extension in [".xlsx", ".xls"]:
        df = pd.read_excel(path, dtype=str)

    else:
        raise ValueError(
            "Only CSV, XLSX and XLS files are supported."
        )

    if df.empty:
        raise ValueError("File contains no records.")

    df.columns = [
        str(column).strip()
        for column in df.columns
    ]

    phone_column = find_column(
        df.columns,
        [
            "phone",
            "mobile",
            "phone_number",
            "mobile_number",
            "contact",
            "number"
        ]
    )

    name_column = find_column(
        df.columns,
        [
            "name",
            "contact_name",
            "full_name",
            "patient_name"
        ]
    )

    if not phone_column:
        raise ValueError(
            "Phone column not found. "
            "Use phone, mobile or phone_number."
        )

    contacts = []
    invalid = 0
    seen = set()
    file_duplicates = 0

    for _, row in df.iterrows():

        phone = normalize_phone(
            row.get(phone_column)
        )

        if not phone:
            invalid += 1
            continue

        if phone in seen:
            file_duplicates += 1
            continue

        seen.add(phone)

        name = ""

        if name_column:
            value = row.get(name_column)
            if not pd.isna(value):
                name = str(value).strip()

        contacts.append({
            "name": name,
            "phone": phone
        })

    return contacts, invalid, file_duplicates


# ==========================================
# IMPORT CONTACTS
# ==========================================

def import_numbers():

    print("\n========== IMPORT CONTACTS ==========")

    file_path = select_file()

    if not file_path:
        print("No file selected.")
        return

    try:

        contacts, invalid, file_duplicates = (
            read_contact_file(file_path)
        )

        if not contacts:
            print("No valid phone numbers found.")
            return

        print("\n========== IMPORT PREVIEW ==========")
        print("Valid contacts:", len(contacts))
        print("Invalid numbers:", invalid)
        print("Duplicates in file:", file_duplicates)

        confirm = input(
            "\nImport these contacts into local database? (y/n): "
        ).strip().lower()

        if confirm != "y":
            print("Import cancelled.")
            return

        added = 0
        database_duplicates = 0

        now = datetime.now().isoformat()

        with get_connection() as connection:

            for contact in contacts:

                cursor = connection.execute("""
                    INSERT OR IGNORE INTO tasks
                    (
                        name,
                        phone,
                        status,
                        consent_confirmed,
                        created_at,
                        updated_at
                    )
                    VALUES (?, ?, 'IMPORTED', 0, ?, ?)
                """, (
                    contact["name"],
                    contact["phone"],
                    now,
                    now
                ))

                if cursor.rowcount == 1:
                    added += 1
                else:
                    database_duplicates += 1

        print("\n========== IMPORT RESULT ==========")
        print("New contacts:", added)
        print("Already in database:", database_duplicates)
        print("Invalid:", invalid)
        print("File duplicates:", file_duplicates)

        logging.info(
            "Import completed: added=%s database_duplicates=%s invalid=%s",
            added,
            database_duplicates,
            invalid
        )

    except Exception as error:

        print("\nImport error:", error)
        logging.exception("Import failed")


# ==========================================
# VIEW ALL TASKS
# ==========================================

def show_tasks():

    with get_connection() as connection:

        df = pd.read_sql_query("""
            SELECT
                id,
                name,
                phone,
                status,
                consent_confirmed,
                created_at
            FROM tasks
            ORDER BY id
        """, connection)

    if df.empty:
        print("\nNo records found.")
        return

    print("\n========== CONTACT LIST ==========")
    print(df.to_string(index=False))


# ==========================================
# PROCESS QUEUE
# ==========================================

def process_queue():

    with get_connection() as connection:

        tasks = connection.execute("""
            SELECT id, name, phone
            FROM tasks
            WHERE status = 'IMPORTED'
            ORDER BY id ASC
        """).fetchall()

    if not tasks:
        print("\nNo imported contacts available.")
        return

    print("\nContacts awaiting consent confirmation:", len(tasks))

    print(
        "\nThis queue does not send OTPs or create accounts."
    )

    for task_id, name, phone in tasks:

        print("\n--------------------------------")
        print("Task ID:", task_id)
        print("Name:", name or "Not provided")
        print("Phone:", phone)

        choice = input(
            "Has this phone owner consented and completed "
            "their own verification? (y/n/s): "
        ).strip().lower()

        if choice == "s":
            print("Queue paused.")
            break

        if choice == "y":

            with get_connection() as connection:

                connection.execute("""
                    UPDATE tasks
                    SET
                        status = 'OWNER_CONFIRMED',
                        consent_confirmed = 1,
                        updated_at = ?
                    WHERE id = ?
                """, (
                    datetime.now().isoformat(),
                    task_id
                ))

            print("Owner confirmation recorded.")

            logging.info(
                "Owner confirmation recorded for task %s",
                task_id
            )

        else:
            print("No change made.")

    print("\nQueue review finished.")


# ==========================================
# UPDATE STATUS MANUALLY
# ==========================================

def update_status():

    task_id = input("Enter Task ID: ").strip()

    if not task_id.isdigit():
        print("Invalid Task ID.")
        return

    with get_connection() as connection:

        task = connection.execute("""
            SELECT id, phone, status, consent_confirmed
            FROM tasks
            WHERE id = ?
        """, (int(task_id),)).fetchone()

        if not task:
            print("Task not found.")
            return

        print("\nPhone:", task[1])
        print("Current Status:", task[2])

        print("\n1. Mark as VERIFIED")
        print("2. Mark as PENDING")
        print("3. Cancel")

        choice = input("Select: ").strip()

        if choice == "1":

            if task[3] != 1:
                print(
                    "Owner consent confirmation is required first."
                )
                return

            new_status = "VERIFIED"

        elif choice == "2":
            new_status = "PENDING"

        else:
            print("Cancelled.")
            return

        connection.execute("""
            UPDATE tasks
            SET status = ?, updated_at = ?
            WHERE id = ?
        """, (
            new_status,
            datetime.now().isoformat(),
            int(task_id)
        ))

    print("Status updated:", new_status)

    logging.info(
        "Task %s updated to %s",
        task_id,
        new_status
    )


# ==========================================
# STATISTICS
# ==========================================

def show_statistics():

    with get_connection() as connection:

        total = connection.execute("""
            SELECT COUNT(*) FROM tasks
        """).fetchone()[0]

        rows = connection.execute("""
            SELECT status, COUNT(*)
            FROM tasks
            GROUP BY status
            ORDER BY status
        """).fetchall()

    print("\n========== STATISTICS ==========")
    print("Total contacts:", total)

    for status, count in rows:
        print(f"{status}: {count}")


# ==========================================
# GENERATE REPORT
# ==========================================

def generate_report():

    with get_connection() as connection:

        df = pd.read_sql_query("""
            SELECT
                id,
                name,
                phone,
                status,
                consent_confirmed,
                created_at,
                updated_at
            FROM tasks
            ORDER BY id
        """, connection)

    filename = REPORT_DIR / (
        "report_" +
        datetime.now().strftime("%Y%m%d_%H%M%S") +
        ".csv"
    )

    df.to_csv(filename, index=False, encoding="utf-8-sig")

    print("\nReport saved:")
    print(filename)

    logging.info("Report generated: %s", filename)


# ==========================================
# MAIN MENU
# ==========================================

def show_menu():

    print("\n")
    print("=" * 48)
    print(f"       {APP_NAME}")
    print(f"              VERSION {VERSION}")
    print("=" * 48)

    print("1. Import CSV / Excel")
    print("2. View All Contacts")
    print("3. Review Consent Queue")
    print("4. Update Contact Status")
    print("5. View Statistics")
    print("6. Generate Report")
    print("7. Exit")

    print("=" * 48)


# ==========================================
# MAIN APPLICATION
# ==========================================

def main():

    initialize_database()

    print(f"\nWelcome to {APP_NAME}")
    print("Database initialized successfully.")

    while True:

        show_menu()

        choice = input("\nSelect Option: ").strip()

        if choice == "1":
            import_numbers()

        elif choice == "2":
            show_tasks()

        elif choice == "3":
            process_queue()

        elif choice == "4":
            update_status()

        elif choice == "5":
            show_statistics()

        elif choice == "6":
            generate_report()

        elif choice == "7":
            print("\nApplication closed.")
            sys.exit(0)

        else:
            print("\nInvalid option!")

        input("\nPress ENTER to continue...")


# ==========================================
# APPLICATION ENTRY POINT
# ==========================================

if __name__ == "__main__":

    try:
        main()

    except KeyboardInterrupt:
        print("\nApplication stopped.")

    except Exception as error:
        print("\nUnexpected error:", error)
        logging.exception("Application crashed")
