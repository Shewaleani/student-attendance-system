"""A small command-line student attendance management system."""

import base64
import csv
import os
import re
import secrets
import sqlite3
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path


DATABASE = Path(__file__).with_name("attendance.db")
OTP_LIFETIME_SECONDS = 300
OTP_MAX_ATTEMPTS = 5
E164_PATTERN = re.compile(r"^\+[1-9]\d{7,14}$")
INDIAN_MOBILE_PATTERN = re.compile(r"^(?:[6-9]\d{9}|\+91[6-9]\d{9})$")


def initialize_database(database=DATABASE):
    """Create the database tables if they do not already exist."""
    with sqlite3.connect(database) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                roll_number TEXT NOT NULL UNIQUE,
                name TEXT NOT NULL,
                course TEXT NOT NULL,
                semester INTEGER NOT NULL CHECK (semester BETWEEN 1 AND 8),
                phone_number TEXT NOT NULL DEFAULT ''
            )
            """
        )
        student_columns = {
            row[1] for row in connection.execute("PRAGMA table_info(students)")
        }
        if "phone_number" not in student_columns:
            connection.execute(
                "ALTER TABLE students ADD COLUMN phone_number TEXT NOT NULL DEFAULT ''"
            )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS attendance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
                attendance_date TEXT NOT NULL,
                status TEXT NOT NULL CHECK (status IN ('Present', 'Absent')),
                UNIQUE (student_id, attendance_date)
            )
            """
        )


def add_student(database, roll_number, name, course, semester, phone_number):
    phone_number = normalize_indian_phone_number(phone_number)
    with sqlite3.connect(database) as connection:
        connection.execute(
            """
            INSERT INTO students
                (roll_number, name, course, semester, phone_number)
            VALUES (?, ?, ?, ?, ?)
            """,
            (roll_number.strip(), name.strip(), course.strip(), semester, phone_number),
        )


def normalize_indian_phone_number(phone_number):
    """Normalize a 10-digit Indian mobile number to E.164 format."""
    phone_number = re.sub(r"[\s()-]", "", phone_number.strip())
    if not INDIAN_MOBILE_PATTERN.fullmatch(phone_number):
        raise ValueError(
            "Enter a valid Indian mobile number: 10 digits or +91 followed by 10 digits."
        )
    if not phone_number.startswith("+91"):
        phone_number = f"+91{phone_number}"
    return phone_number


def list_students(database):
    with sqlite3.connect(database) as connection:
        return connection.execute(
            "SELECT roll_number, name, course, semester FROM students ORDER BY roll_number"
        ).fetchall()


def find_student(database, roll_number):
    with sqlite3.connect(database) as connection:
        return connection.execute(
            """
            SELECT id, roll_number, name, course, semester, phone_number
            FROM students WHERE roll_number = ?
            """,
            (roll_number.strip(),),
        ).fetchone()


def send_sms(phone_number, message):
    account_sid = os.environ.get("TWILIO_ACCOUNT_SID")
    auth_token = os.environ.get("TWILIO_AUTH_TOKEN")
    from_number = os.environ.get("TWILIO_FROM_NUMBER")
    if not account_sid or not auth_token or not from_number:
        raise RuntimeError(
            "Set TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, and TWILIO_FROM_NUMBER "
            "to send login OTPs."
        )
    if not E164_PATTERN.fullmatch(from_number):
        raise RuntimeError("TWILIO_FROM_NUMBER must use E.164 format.")

    url = f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json"
    payload = urllib.parse.urlencode(
        {"To": phone_number, "From": from_number, "Body": message}
    ).encode()
    request = urllib.request.Request(url, data=payload, method="POST")
    request.add_header(
        "Authorization",
        "Basic " + base64.b64encode(f"{account_sid}:{auth_token}".encode()).decode(),
    )
    request.add_header("Content-Type", "application/x-www-form-urlencoded")
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            if response.status != 201:
                raise RuntimeError(f"Twilio returned HTTP {response.status}.")
    except urllib.error.URLError as error:
        status = getattr(error, "code", None)
        if status:
            raise RuntimeError(
                f"Twilio rejected the SMS request (HTTP {status})."
            ) from error
        raise RuntimeError("Could not reach Twilio to send the login OTP.") from error


def authenticate_student(database, roll_number, otp_input=None, sms_sender=None):
    student = find_student(database, roll_number)
    if student is None:
        raise ValueError("No student found with that roll number.")
    if not student[5]:
        raise ValueError(
            "No phone number is registered for this student; ask an administrator "
            "to update the student record."
        )

    otp = f"{secrets.randbelow(1_000_000):06d}"
    if sms_sender is None:
        sms_sender = send_sms
    sms_sender(student[5], f"Your login OTP is {otp}. It expires in 5 minutes.")
    expires_at = time.monotonic() + OTP_LIFETIME_SECONDS
    if otp_input is None:
        otp_input = input

    for _ in range(OTP_MAX_ATTEMPTS):
        if time.monotonic() >= expires_at:
            raise ValueError("OTP expired; request a new login code.")
        entered_otp = otp_input("OTP: ").strip()
        if time.monotonic() >= expires_at:
            raise ValueError("OTP expired; request a new login code.")
        if secrets.compare_digest(entered_otp, otp):
            return student
    raise ValueError("Too many incorrect OTP attempts.")


def mark_attendance(database, roll_number, attendance_date, status):
    student = find_student(database, roll_number)
    if student is None:
        raise ValueError(f"No student found with roll number {roll_number!r}.")
    if status not in ("Present", "Absent"):
        raise ValueError("Status must be Present or Absent.")
    try:
        date.fromisoformat(attendance_date)
    except ValueError as error:
        raise ValueError("Date must use YYYY-MM-DD format.") from error

    with sqlite3.connect(database) as connection:
        connection.execute(
            """
            INSERT INTO attendance (student_id, attendance_date, status)
            VALUES (?, ?, ?)
            ON CONFLICT (student_id, attendance_date)
            DO UPDATE SET status = excluded.status
            """,
            (student[0], attendance_date, status),
        )


def attendance_report(database, roll_number):
    student = find_student(database, roll_number)
    if student is None:
        raise ValueError(f"No student found with roll number {roll_number!r}.")
    with sqlite3.connect(database) as connection:
        records = connection.execute(
            """
            SELECT attendance_date, status FROM attendance
            WHERE student_id = ? ORDER BY attendance_date
            """,
            (student[0],),
        ).fetchall()
    return student, records


def attendance_percentage(records):
    """Return the percentage of Present statuses across attendance records."""
    if not records:
        return 0
    present = sum(status == "Present" for _, status in records)
    return present / len(records) * 100


def export_attendance(database, output_file):
    with sqlite3.connect(database) as connection:
        records = connection.execute(
            """
            SELECT s.roll_number, s.name, s.course, s.semester,
                   a.attendance_date, a.status
            FROM attendance AS a
            JOIN students AS s ON s.id = a.student_id
            ORDER BY a.attendance_date, s.roll_number
            """
        ).fetchall()

    with open(output_file, "w", newline="", encoding="utf-8") as csv_file:
        writer = csv.writer(csv_file)
        writer.writerow(
            ["Roll Number", "Name", "Course", "Semester", "Date", "Status"]
        )
        writer.writerows(records)
    return len(records)


def prompt_for_student():
    roll_number = input("Roll number: ").strip()
    name = input("Student name: ").strip()
    course = input("Course: ").strip()
    semester = int(input("Semester (1-8): "))
    phone_number = input("Indian mobile number (10 digits or +91...): ").strip()
    if not all((roll_number, name, course)):
        raise ValueError("Roll number, name, and course cannot be empty.")
    if not 1 <= semester <= 8:
        raise ValueError("Semester must be between 1 and 8.")
    phone_number = normalize_indian_phone_number(phone_number)
    return roll_number, name, course, semester, phone_number


def display_menu():
    print(
        "\nStudent Attendance Management System\n"
        "1. Add student\n"
        "2. List students\n"
        "3. Search student\n"
        "4. Mark attendance\n"
        "5. View student attendance report\n"
        "6. Export attendance to CSV\n"
        "0. Exit"
    )


def run(database=DATABASE):
    initialize_database(database)
    with sqlite3.connect(database) as connection:
        has_students = connection.execute(
            "SELECT EXISTS(SELECT 1 FROM students)"
        ).fetchone()[0]
    if not has_students:
        print("No students are registered. Create the first student account.")
        try:
            add_student(database, *prompt_for_student())
        except (ValueError, sqlite3.IntegrityError) as error:
            print(f"Error: {error}")
            return

    while True:
        roll_number = input("Roll number to log in: ").strip()
        try:
            student = authenticate_student(database, roll_number)
            print(f"Welcome, {student[2]}.")
            break
        except ValueError as error:
            print(f"Login failed: {error}")
        except RuntimeError as error:
            print(f"Login failed: {error}")
            return

    while True:
        display_menu()
        choice = input("Choose an option: ").strip()

        try:
            if choice == "1":
                add_student(database, *prompt_for_student())
                print("Student added.")
            elif choice == "2":
                students = list_students(database)
                if not students:
                    print("No students registered.")
                for roll, name, course, semester in students:
                    print(f"{roll} | {name} | {course} | Semester {semester}")
            elif choice == "3":
                student = find_student(database, input("Roll number: "))
                if student:
                    print(
                        f"{student[1]} | {student[2]} | {student[3]} | "
                        f"Semester {student[4]}"
                    )
                else:
                    print("Student not found.")
            elif choice == "4":
                roll_number = input("Roll number: ").strip()
                attendance_date = input(
                    f"Date (YYYY-MM-DD, default {date.today().isoformat()}): "
                ).strip() or date.today().isoformat()
                status = input("Status (P=Present, A=Absent): ").strip().upper()
                if status not in ("P", "A"):
                    raise ValueError("Enter P for Present or A for Absent.")
                mark_attendance(
                    database,
                    roll_number,
                    attendance_date,
                    "Present" if status == "P" else "Absent",
                )
                print("Attendance saved.")
            elif choice == "5":
                student, records = attendance_report(
                    database, input("Roll number: ")
                )
                total = len(records)
                present = sum(status == "Present" for _, status in records)
                percentage = attendance_percentage(records)
                print(f"\n{student[2]} ({student[1]})")
                for attendance_date, status in records:
                    print(f"{attendance_date} | {status}")
                print(f"Present: {present}/{total} ({percentage:.1f}%)")
            elif choice == "6":
                output_file = input("CSV filename (default attendance.csv): ").strip()
                output_file = output_file or "attendance.csv"
                count = export_attendance(database, output_file)
                print(f"Exported {count} attendance records to {output_file}.")
            elif choice == "0":
                print("Goodbye.")
                break
            else:
                print("Please choose one of the listed options.")
        except (ValueError, sqlite3.IntegrityError) as error:
            print(f"Error: {error}")
        except (OSError, sqlite3.Error) as error:
            print(f"Could not complete the operation: {error}")


if __name__ == "__main__":
    run()
