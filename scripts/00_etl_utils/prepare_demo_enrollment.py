"""Convert an approved, pseudonymized enrollment export into an ingestion workbook."""

import argparse
from pathlib import Path
from uuid import UUID

import pandas as pd


EXPORT_COLUMNS = (
    "DEMO_STUDENT_KEY",
    "ACADEMIC_YEAR",
    "SEMESTER",
    "PROGRAM",
    "YEAR_LEVEL",
    "ENROLLMENT_STATUS",
    "PROVINCE",
    "REGION",
)


def _is_blank(value):
    return str(value).strip().casefold() in ("", "null", "none")


def _safe_excel_text(value):
    text = "" if value is None else str(value).strip()
    if text.startswith(("=", "+", "-", "@")):
        return "'" + text
    return text


def convert_export(input_csv, output_xlsx):
    """Validate the export allowlist, then create an upload-ready workbook."""
    input_path = Path(input_csv)
    output_path = Path(output_xlsx)

    if not input_path.is_file():
        raise FileNotFoundError(f"Export CSV not found: {input_path}")
    if output_path.suffix.lower() != ".xlsx":
        raise ValueError("Output must be an .xlsx workbook.")
    if input_path.resolve() == output_path.resolve():
        raise ValueError("Input and output paths must be different.")
    if output_path.exists():
        raise FileExistsError(f"Refusing to overwrite existing file: {output_path}")

    export = pd.read_csv(input_path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    if export.columns.duplicated().any():
        raise ValueError("Export contains duplicate column names.")

    actual_columns = set(export.columns)
    expected_columns = set(EXPORT_COLUMNS)
    unexpected = sorted(actual_columns - expected_columns)
    missing = sorted(expected_columns - actual_columns)
    if unexpected or missing:
        raise ValueError(
            "Export columns do not match the approved allowlist. "
            f"Unexpected: {unexpected}; missing: {missing}"
        )
    if export.empty:
        raise ValueError("Export contains no enrollment rows.")

    required = ("ACADEMIC_YEAR", "SEMESTER", "PROGRAM")
    for column in required:
        if export[column].map(_is_blank).any():
            raise ValueError(f"Export contains blank required values in {column}.")

    demo_names = []
    for row_number, key in enumerate(export["DEMO_STUDENT_KEY"], start=2):
        try:
            demo_names.append(f"Learner-{UUID(key).hex}")
        except (ValueError, AttributeError) as exc:
            raise ValueError(
                f"Invalid DEMO_STUDENT_KEY at CSV row {row_number}; expected a UUID."
            ) from exc

    locations = []
    for _, row in export.iterrows():
        locations.append(
            ", ".join(
                value.strip()
                for value in (row["PROVINCE"], row["REGION"])
                if not _is_blank(value)
            )
        )

    workbook = pd.DataFrame(
        {
            "First_Name": ["Demo"] * len(export),
            "Last_Name": demo_names,
            "Academic_Year": export["ACADEMIC_YEAR"].map(_safe_excel_text),
            "Semester": export["SEMESTER"].map(_safe_excel_text),
            "Degree_Program": export["PROGRAM"].map(_safe_excel_text),
            "Year_Level": export["YEAR_LEVEL"].map(_safe_excel_text),
            "Enrollment_Status": export["ENROLLMENT_STATUS"].map(_safe_excel_text),
            "RAW_ADDRESS": pd.Series(locations, index=export.index).map(_safe_excel_text),
        }
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        workbook.to_excel(writer, sheet_name="Enrollment_Export", index=False)
    return len(workbook)


def main():
    parser = argparse.ArgumentParser(
        description="Convert an approved pseudonymized enrollment CSV into an ingestion workbook."
    )
    parser.add_argument("--input", required=True, help="CSV exported from export_demo_enrollment.sql")
    parser.add_argument("--output", required=True, help="New .xlsx output path")
    args = parser.parse_args()

    row_count = convert_export(args.input, args.output)
    print(f"Prepared {row_count} pseudonymized enrollment rows in {Path(args.output).resolve()}")


if __name__ == "__main__":
    main()
