# Student Attendance Management System

A beginner-friendly MCA mini project built with Python's standard library. It
uses SQLite for persistent data storage and provides a menu-driven interface.
No third-party packages are required.

## Features

- Register students with a unique roll number, course, and semester
- List and search registered students
- Record attendance by date; editing the same student's date replaces the old
  status instead of creating a duplicate
- View a student's attendance history and attendance percentage
- Export all attendance records to CSV

## Requirements

- Python 3.9 or newer

## Run

```bash
python main.py
```

The SQLite database (`attendance.db`) is created in this folder on first run.
Use menu option `0` to exit.

## Run tests

```bash
python -m unittest -v
```

## Project summary

**Problem:** Manually tracking student attendance is time-consuming and makes
attendance totals difficult to verify.

**Objective:** Build a small application that stores student details and daily
attendance, produces per-student summaries, and exports records for reporting.

**Technology:** Python, SQLite, CSV.

**Main modules:** Student registration and lookup, attendance entry and
reporting, and CSV export.
