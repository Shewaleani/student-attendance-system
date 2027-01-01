import csv
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from main import (
    add_student,
    authenticate_student,
    attendance_percentage,
    attendance_report,
    export_attendance,
    initialize_database,
    mark_attendance,
    normalize_indian_phone_number,
)


class StudentAttendanceTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "test.db"
        initialize_database(self.database)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_attendance_percentage_handles_empty_and_mixed_records(self):
        self.assertEqual(attendance_percentage([]), 0)
        self.assertEqual(
            attendance_percentage(
                [("2026-12-30", "Present"), ("2026-12-31", "Absent")]
            ),
            50,
        )

    def test_indian_mobile_numbers_are_normalized_and_validated(self):
        self.assertEqual(normalize_indian_phone_number("9876543210"), "+919876543210")
        self.assertEqual(
            normalize_indian_phone_number("+91 98765-43210"), "+919876543210"
        )
        with self.assertRaisesRegex(ValueError, "valid Indian mobile"):
            normalize_indian_phone_number("1234567890")

    def test_login_sends_otp_and_accepts_matching_code(self):
        add_student(self.database, "MCA01", "Asha Rao", "MCA", 2, "9876543210")
        sender = Mock()
        with patch("main.secrets.randbelow", return_value=123):
            student = authenticate_student(
                self.database,
                "MCA01",
                otp_input=Mock(return_value="000123"),
                sms_sender=sender,
            )

        self.assertEqual(student[1], "MCA01")
        sender.assert_called_once()
        self.assertEqual(sender.call_args.args[0], "+919876543210")
        self.assertIn("000123", sender.call_args.args[1])

    def test_login_rejects_wrong_otp_after_five_attempts(self):
        add_student(self.database, "MCA01", "Asha Rao", "MCA", 2, "9876543210")
        with patch("main.secrets.randbelow", return_value=123):
            with self.assertRaisesRegex(ValueError, "Too many incorrect"):
                authenticate_student(
                    self.database,
                    "MCA01",
                    otp_input=Mock(return_value="wrong"),
                    sms_sender=Mock(),
                )

    def test_login_rejects_expired_otp(self):
        add_student(self.database, "MCA01", "Asha Rao", "MCA", 2, "9876543210")
        with patch("main.secrets.randbelow", return_value=123):
            with patch("main.time.monotonic", side_effect=[100, 101, 400]):
                with self.assertRaisesRegex(ValueError, "OTP expired"):
                    authenticate_student(
                        self.database,
                        "MCA01",
                        otp_input=Mock(return_value="000123"),
                        sms_sender=Mock(),
                    )

    def test_initialize_database_adds_phone_to_existing_student_table(self):
        legacy_database = Path(self.temp_dir.name) / "legacy.db"
        with sqlite3.connect(legacy_database) as connection:
            connection.execute(
                """
                CREATE TABLE students (
                    id INTEGER PRIMARY KEY,
                    roll_number TEXT NOT NULL UNIQUE,
                    name TEXT NOT NULL,
                    course TEXT NOT NULL,
                    semester INTEGER NOT NULL
                )
                """
            )

        initialize_database(legacy_database)
        with sqlite3.connect(legacy_database) as connection:
            columns = {
                row[1] for row in connection.execute("PRAGMA table_info(students)")
            }
        self.assertIn("phone_number", columns)

    def test_marking_again_updates_existing_attendance(self):
        add_student(self.database, "MCA01", "Asha Rao", "MCA", 2, "9876543210")

        mark_attendance(self.database, "MCA01", "2026-12-31", "Absent")
        mark_attendance(self.database, "MCA01", "2026-12-31", "Present")

        _, records = attendance_report(self.database, "MCA01")
        self.assertEqual(records, [("2026-12-31", "Present")])

    def test_attendance_requires_existing_student_and_valid_date(self):
        with self.assertRaisesRegex(ValueError, "No student found"):
            mark_attendance(self.database, "missing", "2026-12-31", "Present")

        add_student(self.database, "MCA01", "Asha Rao", "MCA", 2, "9876543210")
        with self.assertRaisesRegex(ValueError, "YYYY-MM-DD"):
            mark_attendance(self.database, "MCA01", "31-12-2026", "Present")

    def test_export_writes_header_and_attendance_rows(self):
        add_student(self.database, "MCA01", "Asha Rao", "MCA", 2, "9876543210")
        mark_attendance(self.database, "MCA01", "2026-12-31", "Present")
        output = Path(self.temp_dir.name) / "attendance.csv"

        self.assertEqual(export_attendance(self.database, output), 1)
        with output.open(newline="", encoding="utf-8") as csv_file:
            rows = list(csv.reader(csv_file))
        self.assertEqual(rows[0], ["Roll Number", "Name", "Course", "Semester", "Date", "Status"])
        self.assertEqual(rows[1], ["MCA01", "Asha Rao", "MCA", "2", "2026-12-31", "Present"])


if __name__ == "__main__":
    unittest.main()
