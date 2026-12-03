"""
test_markly.py - End-to-end validation and unit tests for Markly.
"""

import os
import sys
import unittest

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

PROJECT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

from modules.pdf_reader import extract_marksheet, ASSESSMENT_ORDER, ASSESSMENT_MAX
from modules.data_processor import (
    process_and_validate,
    build_verified_dataframe,
    parse_mark_cell,
)
from modules.analysis import (
    get_dashboard_summary,
    get_assessment_averages,
    get_subject_analyses,
    search_students,
    get_student_analysis,
    plot_subject_averages,
    plot_assessment_averages,
    plot_subject_avg_vs_highest,
    plot_student_vs_class,
)
from modules.reports import generate_class_report_pdf, generate_student_report_pdf

REFERENCE_PDF = os.path.abspath(
    os.path.join(PROJECT_DIR, "..", "data", "S1 F FIRST SERIES MARKS.pdf")
)


class TestMarkly(unittest.TestCase):

    def test_reference_pdf_extraction_and_validation(self):
        if not os.path.exists(REFERENCE_PDF):
            self.skipTest("Reference PDF not found.")

        extraction = extract_marksheet(REFERENCE_PDF, filename="S1 F FIRST SERIES MARKS.pdf")
        self.assertEqual(extraction["page_count"], 7)
        self.assertEqual(extraction["pages_scanned"], [1, 2, 3])
        self.assertEqual(len(extraction["raw_rows"]), 46)

        processed = process_and_validate(extraction)
        validation = processed["validation"]
        preview_df = processed["preview_df"]

        self.assertTrue(validation["is_clean"], f"Unexpected errors: {validation['errors']}")
        self.assertEqual(validation["total_records"], 46)
        self.assertEqual(len(validation["errors"]), 0)

        # Verify A1-A6 are 6 separate columns in preview
        for col in ["A1", "A2", "A3", "A4", "A5", "A6"]:
            self.assertIn(col, preview_df.columns)

        # Check first student record (EE26F01)
        first = preview_df.iloc[0]
        self.assertEqual(first["Roll Number"], "EE26F01")
        self.assertEqual(first["Student Name"], "AABIS MUHAMMED S")
        self.assertEqual(first["A1"], "29")
        self.assertEqual(first["A2"], "34")
        self.assertEqual(first["A3"], "28.50")
        self.assertEqual(first["A4"], "13")
        self.assertEqual(first["A5"], "13.50")
        self.assertEqual(first["A6"], "9")
        self.assertEqual(float(first["Total Marks"]), 127.0)
        self.assertEqual(float(first["Percentage"]), 63.5)

        # Check last student record (EE26F46)
        last = preview_df.iloc[-1]
        self.assertEqual(last["Roll Number"], "EE26F46")
        self.assertEqual(last["Student Name"], "VISHAK ZACHARIA PRAVEEN")
        self.assertEqual(last["A1"], "20")
        self.assertEqual(last["A2"], "25")
        self.assertEqual(last["A3"], "13")
        self.assertEqual(last["A4"], "30.50")
        self.assertEqual(last["A5"], "7")
        self.assertEqual(last["A6"], "4.50")
        self.assertEqual(float(last["Total Marks"]), 100.0)
        self.assertEqual(float(last["Percentage"]), 50.0)

        # Check EE26F31 MIZANA FATHIMA (AB vs blank distinction)
        mizana_raw = next(r for r in processed["parsed_rows"] if r["roll_no"] == "EE26F31")
        self.assertEqual(mizana_raw["name"], "MIZANA FATHIMA")
        self.assertEqual(mizana_raw["status_A1"], "PRESENT")
        self.assertEqual(mizana_raw["status_A2"], "AB")
        self.assertEqual(mizana_raw["raw_A2"], "AB")
        self.assertEqual(mizana_raw["status_A3"], "PRESENT")
        self.assertEqual(mizana_raw["status_A4"], "BLANK")
        self.assertEqual(mizana_raw["raw_A4"], "")
        self.assertEqual(mizana_raw["status_A5"], "BLANK")
        self.assertEqual(mizana_raw["status_A6"], "BLANK")
        self.assertEqual(mizana_raw["total_marks"], 65.0)
        self.assertEqual(mizana_raw["percentage"], 32.5)

        # Check EE26F37 P A BIYOOSHA (explicit numeric 0 must be PRESENT, not AB or BLANK)
        biyoosha_raw = next(r for r in processed["parsed_rows"] if r["roll_no"] == "EE26F37")
        self.assertEqual(biyoosha_raw["status_A5"], "PRESENT")
        self.assertEqual(biyoosha_raw["num_A5"], 0.0)

        # Build verified analytical DataFrame and test analytics
        df = build_verified_dataframe(processed["parsed_rows"])
        self.assertEqual(len(df), 46)

        mizana_df = df[df["roll_no"] == "EE26F31"].iloc[0]
        self.assertEqual(mizana_df["A2"], 0.0)
        self.assertTrue(pd.isna(mizana_df["A4"]))
        self.assertTrue(pd.isna(mizana_df["A5"]))
        self.assertTrue(pd.isna(mizana_df["A6"]))

        summary = get_dashboard_summary(df)
        self.assertEqual(summary["total_students"], 46)
        self.assertEqual(summary["num_subjects"], 5)
        self.assertEqual(summary["num_assessments"], 6)
        self.assertEqual(summary["toppers"][0]["roll_no"], "EE26F25")
        self.assertEqual(summary["toppers"][0]["total_marks"], 190.0)

        # Verify A1-A6 averages match PDF Class Average row
        ass_df = get_assessment_averages(df)
        self.assertEqual(list(ass_df["Assessment"]), ASSESSMENT_ORDER)
        avg_map = dict(zip(ass_df["Assessment"], ass_df["Average Marks"]))
        self.assertAlmostEqual(round(avg_map["A1"], 1), 22.2, places=1)
        self.assertAlmostEqual(round(avg_map["A2"], 1), 26.0, places=1)
        self.assertAlmostEqual(round(avg_map["A3"], 1), 21.2, places=1)
        self.assertAlmostEqual(round(avg_map["A4"], 1), 22.2, places=1)
        self.assertAlmostEqual(round(avg_map["A5"], 1), 6.9, places=1)
        self.assertAlmostEqual(round(avg_map["A6"], 1), 5.0, places=1)

        # Verify subject toppers including ties (UCEST105 has 2 toppers at 40.0)
        sub_analyses = get_subject_analyses(df)
        ucest = next(s for s in sub_analyses if s["code"] == "UCEST105")
        self.assertEqual(ucest["highest_marks"], 40.0)
        self.assertEqual(len(ucest["toppers"]), 2)
        self.assertEqual({t["roll_no"] for t in ucest["toppers"]}, {"EE26F25", "EE26F34"})

        # Verify rank is NOT exposed in search_students, ONLY inside get_student_analysis
        search_df = search_students(df, "DEVAMRITHA")
        self.assertNotIn("rank", search_df.columns)
        self.assertEqual(len(search_df), 1)
        self.assertEqual(search_df.iloc[0]["roll_no"], "EE26F17")

        profile = get_student_analysis(df, "EE26F17")
        self.assertIsNotNone(profile)
        self.assertIn("rank", profile)
        self.assertEqual(profile["total_marks"], 110.0)
        self.assertEqual(profile["percentage"], 55.0)
        self.assertEqual(len(profile["assessments"]), 6)
        self.assertEqual(len(profile["subjects"]), 5)

        # Verify Matplotlib charts & ReportLab PDF generation
        for fig in [
            plot_subject_averages(sub_analyses),
            plot_assessment_averages(ass_df),
            plot_subject_avg_vs_highest(sub_analyses),
            plot_student_vs_class(profile),
        ]:
            self.assertIsNotNone(fig)
            plt.close(fig)

        class_pdf = generate_class_report_pdf(
            df, extraction["metadata"], summary, sub_analyses, ass_df
        )
        self.assertTrue(class_pdf.startswith(b"%PDF"))

        student_pdf = generate_student_report_pdf(profile, extraction["metadata"])
        self.assertTrue(student_pdf.startswith(b"%PDF"))

    def test_validation_detects_errors_without_silent_modification(self):
        fake_extraction = {
            "filename": "bad.pdf",
            "page_count": 1,
            "pages_scanned": [1],
            "metadata": {"registered_count": 4},
            "pymupdf_rolls": ["EE26F01", "EE26F03"],
            "raw_rows": [
                {
                    "source_page": 1,
                    "source_row": 1,
                    "raw_roll": "EE26F01",
                    "raw_name": "STUDENT ONE",
                    "raw_A1": "45",      # Out of bounds (>40)
                    "raw_A2": "30",
                    "raw_A3": "20",
                    "raw_A4": "20",
                    "raw_A5": "25",      # Out of bounds (>20)
                    "raw_A6": "10",
                    "raw_total": "140/200",  # Mismatch vs 150
                    "raw_pct": "70",         # Mismatch vs 75
                },
                {
                    "source_page": 1,
                    "source_row": 2,
                    "raw_roll": "EE26F01",   # Duplicate roll
                    "raw_name": "STUDENT TWO",
                    "raw_A1": "XYZ",         # Invalid value
                    "raw_A2": "AB",
                    "raw_A3": "",
                    "raw_A4": "10",
                    "raw_A5": "5",
                    "raw_A6": "5",
                    "raw_total": "50/200",
                    "raw_pct": "25",
                },
                {
                    "source_page": 1,
                    "source_row": 3,
                    "raw_roll": "EE26F03",   # EE26F02 missing!
                    "raw_name": "STUDENT THREE",
                    "raw_A1": "20",
                    "raw_A2": "20",
                    "raw_A3": "20",
                    "raw_A4": "20",
                    "raw_A5": "10",
                    "raw_A6": "10",
                    "raw_total": "100/200",
                    "raw_pct": "50",
                },
            ],
        }
        processed = process_and_validate(fake_extraction)
        v = processed["validation"]
        self.assertFalse(v["is_clean"])
        self.assertEqual(v["duplicate_rolls"], ["EE26F01"])
        self.assertEqual(v["missing_rolls"], ["EE26F02"])
        # Original ambiguous values preserved in preview without silent rewriting
        row0 = processed["preview_df"].iloc[0]
        self.assertEqual(row0["A1"], "45")
        self.assertEqual(row0["A5"], "25")
        self.assertEqual(float(row0["Total Marks"]), 140.0)
        self.assertEqual(float(row0["Percentage"]), 70.0)

    def test_parse_mark_cell_distinctions(self):
        self.assertEqual(parse_mark_cell("AB")["status"], "AB")
        self.assertEqual(parse_mark_cell("")["status"], "BLANK")
        self.assertEqual(parse_mark_cell("0")["status"], "PRESENT")
        self.assertEqual(parse_mark_cell("0")["numeric"], 0.0)
        self.assertEqual(parse_mark_cell("29.50")["numeric"], 29.5)
        self.assertEqual(parse_mark_cell("N/A")["status"], "INVALID")


if __name__ == "__main__":
    unittest.main()
