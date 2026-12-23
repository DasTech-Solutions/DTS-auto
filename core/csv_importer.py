
import csv
import re
from pathlib import Path


def normalize_phone(phone):
    if not phone:
        return ""

    phone = re.sub(r"\D", "", str(phone))

    if len(phone) == 12 and phone.startswith("91"):
        phone = phone[2:]

    if len(phone) == 11 and phone.startswith("0"):
        phone = phone[1:]

    if len(phone) != 10:
        return ""

    return phone


def import_csv(file_path):
    path = Path(file_path)

    if not path.exists() or path.suffix.lower() != ".csv":
        raise ValueError("Valid CSV file not found.")

    contacts = []
    seen = set()

    with path.open("r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)

        if not reader.fieldnames:
            raise ValueError("CSV header is missing.")

        phone_column = next(
            (
                col for col in reader.fieldnames
                if col.strip().lower() in
                ("phone", "mobile", "phone_number", "mobile_number")
            ),
            None
        )

        name_column = next(
            (
                col for col in reader.fieldnames
                if col.strip().lower() in ("name", "contact_name")
            ),
            None
        )

        if not phone_column:
            raise ValueError("Phone column not found.")

        for row in reader:
            phone = normalize_phone(row.get(phone_column))

            if not phone or phone in seen:
                continue

            seen.add(phone)

            contacts.append({
                "name": (
                    row.get(name_column, "").strip()
                    if name_column else ""
                ),
                "phone": phone
            })

    return contacts
