# Student Attendance Management System

A mini project built with Python's standard library. It
uses SQLite for persistent data storage and provides a menu-driven interface.
No third-party packages are required.

## Features

- Register students with a unique roll number, course, and semester
- Require a roll-number login with a time-limited SMS OTP
- List and search registered students
- Record attendance by date; editing the same student's date replaces the old
  status instead of creating a duplicate
- View a student's attendance history and attendance percentage
- Export all attendance records to CSV

## Requirements

- Python 3.9 or newer

## Run

Configure Twilio SMS delivery before starting the app:

```bash
export TWILIO_ACCOUNT_SID="your-account-sid"
export TWILIO_AUTH_TOKEN="your-auth-token"
export TWILIO_FROM_NUMBER="+15551234567"
```

Enter an Indian mobile number as 10 digits (for example, `9876543210`) or in
`+91` format; the app stores it in E.164 format. A new database prompts for an
initial student registration; the app then sends a six-digit OTP to that
student's registered number. The menu is available only after successful OTP
verification. Existing databases are migrated to include a phone-number field,
but each existing student must have a valid number added before they can log
in. An administrator can set existing numbers with a SQLite update such as:

```sql
UPDATE students SET phone_number = '+919876543210' WHERE roll_number = 'MCA01';
```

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

**Main modules:** Student registration and OTP login, attendance entry and
reporting, and CSV export.
