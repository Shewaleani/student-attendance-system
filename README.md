# Student Attendance Management System

A command-line attendance tracker for Indian schools and colleges. It stores
student records and daily attendance in SQLite, requires a roll-number login
with an SMS OTP, and exports attendance reports to CSV.

## Features

- Register students with a unique roll number, name, course, semester, and
  Indian mobile number
- Log in using a roll number and a six-digit OTP sent by Twilio SMS
- Record a student's attendance as Present or Absent for a date
- Update an existing attendance entry instead of creating a duplicate
- View attendance history and the student's attendance percentage
- Export attendance records to CSV

## Use cases

- Maintain daily attendance for a class or college course
- Correct a student's attendance entry for a date that was already recorded
- Review an individual student's attendance history and percentage
- Export records for spreadsheet-based reporting

## Demo

The screenshot shows the CLI running through first-student registration, OTP
login, attendance entry, and report viewing. Its SMS sender was mocked for the
demo; **no real SMS was sent**.

![Student attendance CLI demo](docs/images/cli-demo.png)

## Technology

- **Python 3.9+** for the menu-driven application
- **SQLite** for local student and attendance data
- **CSV** from the Python standard library for report export
- **Twilio Messages REST API** for SMS delivery, called with Python's
  `urllib` standard-library modules (no third-party Python packages required)
- **`secrets` and `time`** for generating and expiring OTPs

## How it works

1. `initialize_database()` creates the student and attendance tables. On an
   existing database, it adds the `phone_number` column if it is missing.
2. On a new database, the app prompts for the first student record so there is
   an account that can log in.
3. The student enters their roll number. The app generates a six-digit OTP and
   sends it to the Indian mobile number saved on that student's record.
4. `authenticate_student()` accepts the OTP for five minutes and allows up to
   five attempts. Only after successful verification does the app show the
   attendance menu.
5. Menu actions call the student, attendance, reporting, and CSV functions in
   `main.py`. Attendance is unique per student and date; saving it again
   updates its status.

The `students` table stores roll number, name, course, semester, and phone
number. The `attendance` table stores the student reference, date, and status,
with a uniqueness constraint on `(student_id, attendance_date)`.

## Setup and run

Use Python 3.9 or newer. Configure your Twilio account credentials in the
environment; do not put real credentials in source code or commit them:

```bash
export TWILIO_ACCOUNT_SID="your-account-sid"
export TWILIO_AUTH_TOKEN="your-auth-token"
export TWILIO_FROM_NUMBER="your-twilio-sender-number-in-E.164-format"
```

The Twilio account and sender must be enabled to deliver SMS messages to the
Indian mobile numbers used by the students.

Start the app:

```bash
python main.py
```

On the first run, create the initial student account when prompted. Phone
numbers can be entered as a 10-digit Indian mobile number (for example,
`9876543210`) or as `+91` followed by the number. The app stores the number in
E.164 format. The SQLite database, `attendance.db`, is created beside
`main.py`.

For an existing database, the migration adds `phone_number` but does not infer
or populate phone numbers. An administrator must update each existing
student's number before that student can log in. For example:

```sql
UPDATE students
SET phone_number = '+919876543210'
WHERE roll_number = 'MCA01';
```

Choose `0` in the menu to exit.

## Run tests

The tests use temporary databases and mock SMS delivery, so they do not send
real messages:

```bash
python -m unittest -v
```

## Project files

- `main.py` — database setup and migration, registration, Twilio OTP login,
  attendance operations, reports, CSV export, and CLI menu
- `test_main.py` — tests for attendance, database migration, phone-number
  validation, and OTP login
- `docs/images/cli-demo.png` — screenshot of a mocked end-to-end CLI demo

## Scope

This is a small local CLI project, not a hosted multi-user service. After a
student logs in, the current menu exposes all application actions; it does not
yet implement separate student, teacher, or administrator roles. The database
is a local file and should be backed up as needed.
