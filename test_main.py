import csv
import tempfile
import unittest
from pathlib import Path

from main import (
    add_student,
    attendance_percentage,
    attendance_report,
    export_attendance,
    initialize_database,
    mark_attendance,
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

    def test_marking_again_updates_existing_attendance(self):
        add_student(self.database, "MCA01", "Asha Rao", "MCA", 2)

        mark_attendance(self.database, "MCA01", "2026-12-31", "Absent")
        mark_attendance(self.database, "MCA01", "2026-12-31", "Present")

        _, records = attendance_report(self.database, "MCA01")
        self.assertEqual(records, [("2026-12-31", "Present")])

    def test_attendance_requires_existing_student_and_valid_date(self):
        with self.assertRaisesRegex(ValueError, "No student found"):
            mark_attendance(self.database, "missing", "2026-12-31", "Present")

        add_student(self.database, "MCA01", "Asha Rao", "MCA", 2)
        with self.assertRaisesRegex(ValueError, "YYYY-MM-DD"):
            mark_attendance(self.database, "MCA01", "31-12-2026", "Present")

    def test_export_writes_header_and_attendance_rows(self):
        add_student(self.database, "MCA01", "Asha Rao", "MCA", 2)
        mark_attendance(self.database, "MCA01", "2026-12-31", "Present")
        output = Path(self.temp_dir.name) / "attendance.csv"

        self.assertEqual(export_attendance(self.database, output), 1)
        with output.open(newline="", encoding="utf-8") as csv_file:
            rows = list(csv.reader(csv_file))
        self.assertEqual(rows[0], ["Roll Number", "Name", "Course", "Semester", "Date", "Status"])
        self.assertEqual(rows[1], ["MCA01", "Asha Rao", "MCA", "2", "2026-12-31", "Present"])


if __name__ == "__main__":
    unittest.main()
