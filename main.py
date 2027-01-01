"""A small command-line student attendance management system."""

import csv
import sqlite3
from datetime import date
from pathlib import Path


DATABASE = Path(__file__).with_name("attendance.db")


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
                semester INTEGER NOT NULL CHECK (semester BETWEEN 1 AND 8)
            )
            """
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


def add_student(database, roll_number, name, course, semester):
    with sqlite3.connect(database) as connection:
        connection.execute(
            "INSERT INTO students (roll_number, name, course, semester) VALUES (?, ?, ?, ?)",
            (roll_number.strip(), name.strip(), course.strip(), semester),
        )


def list_students(database):
    with sqlite3.connect(database) as connection:
        return connection.execute(
            "SELECT roll_number, name, course, semester FROM students ORDER BY roll_number"
        ).fetchall()


def find_student(database, roll_number):
    with sqlite3.connect(database) as connection:
        return connection.execute(
            "SELECT id, roll_number, name, course, semester FROM students WHERE roll_number = ?",
            (roll_number.strip(),),
        ).fetchone()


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
    if not all((roll_number, name, course)):
        raise ValueError("Roll number, name, and course cannot be empty.")
    if not 1 <= semester <= 8:
        raise ValueError("Semester must be between 1 and 8.")
    return roll_number, name, course, semester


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
