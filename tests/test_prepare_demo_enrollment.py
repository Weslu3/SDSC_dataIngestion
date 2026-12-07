import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parents[1] / "scripts" / "00_etl_utils"
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from prepare_demo_enrollment import convert_export


class PrepareDemoEnrollmentTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.root = Path(self.temp_dir.name)
        self.csv_path = self.root / "approved_export.csv"
        self.xlsx_path = self.root / "demo_upload.xlsx"

    def _write_export(self, extra_columns=None):
        rows = [
            {
                "DEMO_STUDENT_KEY": "6f3a90f4-05be-4d82-9124-699a12345678",
                "ACADEMIC_YEAR": "2024-2025",
                "SEMESTER": "1st Semester",
                "PROGRAM": "BS Nursing",
                "YEAR_LEVEL": "1st Year",
                "ENROLLMENT_STATUS": "New",
                "PROVINCE": "Metro Manila",
                "REGION": "NCR",
            },
            {
                "DEMO_STUDENT_KEY": "db7e50f9-c064-4079-824f-13d036789abc",
                "ACADEMIC_YEAR": "2024-2025",
                "SEMESTER": "1st Semester",
                "PROGRAM": "BS Nursing",
                "YEAR_LEVEL": "2nd Year",
                "ENROLLMENT_STATUS": "Old",
                "PROVINCE": "",
                "REGION": "NCR",
            },
        ]
        if extra_columns:
            rows[0].update(extra_columns)
        pd.DataFrame(rows).to_csv(self.csv_path, index=False)

    def test_creates_workbook_with_actual_facts_and_synthetic_identity(self):
        self._write_export()

        self.assertEqual(convert_export(self.csv_path, self.xlsx_path), 2)

        workbook = pd.read_excel(self.xlsx_path, sheet_name="Enrollment_Export")
        self.assertEqual(
            list(workbook.columns),
            [
                "First_Name",
                "Last_Name",
                "Academic_Year",
                "Semester",
                "Degree_Program",
                "Year_Level",
                "Enrollment_Status",
                "RAW_ADDRESS",
            ],
        )
        self.assertEqual(workbook["First_Name"].tolist(), ["Demo", "Demo"])
        self.assertEqual(workbook["Last_Name"].nunique(), 2)
        self.assertEqual(workbook["Degree_Program"].tolist(), ["BS Nursing", "BS Nursing"])
        self.assertEqual(workbook["RAW_ADDRESS"].tolist(), ["Metro Manila, NCR", "NCR"])
        self.assertNotIn("DEMO_STUDENT_KEY", workbook.columns)

    def test_rejects_unapproved_columns(self):
        self._write_export({"EMAIL": "student@example.invalid"})

        with self.assertRaisesRegex(ValueError, "Unexpected"):
            convert_export(self.csv_path, self.xlsx_path)

    def test_rejects_invalid_pseudonymous_key(self):
        self._write_export()
        export = pd.read_csv(self.csv_path, dtype=str, keep_default_na=False)
        export.loc[0, "DEMO_STUDENT_KEY"] = "not-a-uuid"
        export.to_csv(self.csv_path, index=False)

        with self.assertRaisesRegex(ValueError, "expected a UUID"):
            convert_export(self.csv_path, self.xlsx_path)

    def test_escapes_formula_like_category_values(self):
        self._write_export()
        export = pd.read_csv(self.csv_path, dtype=str, keep_default_na=False)
        export.loc[0, "PROGRAM"] = "=1+1"
        export.to_csv(self.csv_path, index=False)

        convert_export(self.csv_path, self.xlsx_path)

        workbook = pd.read_excel(self.xlsx_path, sheet_name="Enrollment_Export")
        self.assertEqual(workbook.loc[0, "Degree_Program"], "'=1+1")


if __name__ == "__main__":
    unittest.main()
