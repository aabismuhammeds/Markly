"""
reports.py - ReportLab PDF Report Generation for Markly.

Generates:
1. Class Analytics Report (PDF) - Overview KPIs, overall topper(s), subject averages & toppers,
   separate A1-A6 assessment averages, and roll-sorted student marks table (no rank column).
2. Individual Student Report (PDF) - Student info, total marks, percentage, individual rank,
   assessment-wise marks (A1-A6), and subject-wise comparison.
"""

import io
import os
from typing import Any, Dict, List, Optional

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import letter, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from modules.pdf_reader import ASSESSMENT_ORDER

FOREST_GREEN = colors.HexColor("#1B4332")
FOREST_TINT = colors.HexColor("#E9F5EE")
LIGHT_GREY = colors.HexColor("#F4F6F5")
BORDER_GREY = colors.HexColor("#D1D5DB")
TEXT_DARK = colors.HexColor("#111827")
TEXT_MUTED = colors.HexColor("#4B5563")


def _build_styles() -> Dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "MnTitle",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=17,
            leading=21,
            textColor=FOREST_GREEN,
            alignment=TA_CENTER,
        ),
        "subtitle": ParagraphStyle(
            "MnSubtitle",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=13,
            textColor=TEXT_MUTED,
            alignment=TA_CENTER,
        ),
        "h2": ParagraphStyle(
            "MnH2",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=11.5,
            leading=15,
            textColor=FOREST_GREEN,
            spaceBefore=10,
            spaceAfter=5,
            alignment=TA_LEFT,
        ),
        "cell": ParagraphStyle(
            "MnCell",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8,
            leading=10,
            textColor=TEXT_DARK,
        ),
        "header": ParagraphStyle(
            "MnHeader",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=10,
            textColor=colors.white,
            alignment=TA_CENTER,
        ),
    }


def _format_cell_display(row: pd.Series, code: str) -> str:
    """Formats A1..A6 display value preserving AB and Blank cleanly."""
    status = row.get(f"status_{code}", "PRESENT")
    if status == "AB":
        return "AB"
    if status == "BLANK":
        return "Blank"
    raw_val = row.get(f"raw_{code}", "")
    return str(raw_val) if raw_val else str(row.get(code, ""))


def generate_class_report_pdf(
    df: pd.DataFrame,
    metadata: Dict[str, Any],
    summary: Dict[str, Any],
    subject_analyses: List[Dict[str, Any]],
    assessment_df: pd.DataFrame,
    save_path: Optional[str] = None,
) -> bytes:
    """Generates a complete Class Analytics PDF using ReportLab."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(letter),
        leftMargin=32,
        rightMargin=32,
        topMargin=32,
        bottomMargin=32,
    )
    styles = _build_styles()
    elements = []

    elements.append(Paragraph("Markly — Class Academic Analytics", styles["title"]))
    elements.append(Spacer(1, 3))
    sub_line = (
        f"{metadata.get('college', 'College of Engineering Chengannur')} • "
        f"{metadata.get('branch', 'B Tech EEE')} • "
        f"{metadata.get('semester', 'Semester 1')} ({metadata.get('academic_year', '')})"
    )
    elements.append(Paragraph(sub_line, styles["subtitle"]))
    elements.append(Spacer(1, 10))

    topper_text = ", ".join(
        f"{t['name']} ({t['roll_no']}) — {t['total_marks']}/200 ({t['percentage']}%)"
        for t in summary.get("toppers", [])
    ) or "N/A"

    kpi_data = [
        ["Total Students", str(summary.get("total_students", 0)), "Number of Subjects", str(summary.get("num_subjects", 5))],
        ["Class Average", f"{summary.get('class_avg_marks', 0)} / 200 ({summary.get('class_avg_pct', 0)}%)", "Assessments", "6 (A1–A6 Separate)"],
        ["Overall Class Topper(s)", Paragraph(topper_text, styles["cell"]), "Source PDF", Paragraph(str(metadata.get("filename", "")), styles["cell"])],
    ]
    kpi_table = Table(kpi_data, colWidths=[125, 235, 115, 250])
    kpi_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), LIGHT_GREY),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("TEXTCOLOR", (0, 0), (-1, -1), TEXT_DARK),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER_GREY),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(kpi_table)
    elements.append(Spacer(1, 10))

    # Subject-wise Averages & Toppers
    elements.append(Paragraph("Subject-Wise Performance & Toppers", styles["h2"]))
    sub_rows = [
        [
            Paragraph("Code", styles["header"]),
            Paragraph("Subject Name", styles["header"]),
            Paragraph("Assessments", styles["header"]),
            Paragraph("Max", styles["header"]),
            Paragraph("Avg Marks", styles["header"]),
            Paragraph("Avg %", styles["header"]),
            Paragraph("Highest", styles["header"]),
            Paragraph("Subject Topper(s)", styles["header"]),
        ]
    ]
    for s in subject_analyses:
        toppers_str = ", ".join(f"{t['name']} ({t['roll_no']}, {t['marks']})" for t in s["toppers"])
        sub_rows.append(
            [
                Paragraph(s["code"], styles["cell"]),
                Paragraph(s["name"], styles["cell"]),
                ", ".join(s["assessments"]),
                str(int(s["max_marks"])),
                str(s["average_marks"]),
                f"{s['average_pct']}%",
                str(s["highest_marks"]),
                Paragraph(toppers_str, styles["cell"]),
            ]
        )
    sub_table = Table(sub_rows, colWidths=[62, 195, 72, 35, 55, 45, 48, 213])
    sub_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), FOREST_GREEN),
                ("ALIGN", (2, 1), (6, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER_GREY),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_GREY]),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(sub_table)
    elements.append(Spacer(1, 10))

    # Assessment-wise Averages (A1-A6 Separate)
    elements.append(Paragraph("Assessment-Wise Averages (A1–A6 Separate)", styles["h2"]))
    ass_rows = [
        [
            Paragraph("Assessment", styles["header"]),
            Paragraph("Subject", styles["header"]),
            Paragraph("Max Marks", styles["header"]),
            Paragraph("Average Marks", styles["header"]),
            Paragraph("Average (%)", styles["header"]),
            Paragraph("Highest Mark", styles["header"]),
            Paragraph("Evaluated", styles["header"]),
            Paragraph("AB", styles["header"]),
            Paragraph("Blank", styles["header"]),
        ]
    ]
    for _, row in assessment_df.iterrows():
        ass_rows.append(
            [
                row["Assessment"],
                row["Subject"],
                str(row["Max Marks"]),
                str(row["Average Marks"]),
                f"{row['Average (%)']}%",
                str(row["Highest Mark"]),
                str(row["Evaluated"]),
                str(row["Absent (AB)"]),
                str(row["Blank"]),
            ]
        )
    ass_table = Table(ass_rows, colWidths=[75, 85, 70, 90, 80, 85, 80, 80, 80])
    ass_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), FOREST_GREEN),
                ("ALIGN", (0, 1), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER_GREY),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_GREY]),
                ("FONTSIZE", (0, 1), (-1, -1), 8.5),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(ass_table)

    # Full Student Records Table (Sorted strictly by Roll Number; NO Rank column)
    elements.append(PageBreak())
    elements.append(Paragraph("Verified Student Marksheet Summary (Roll-Number Order)", styles["h2"]))
    roster_rows = [
        [
            Paragraph("Roll No.", styles["header"]),
            Paragraph("Student Name", styles["header"]),
            Paragraph("A1<br/>(40)", styles["header"]),
            Paragraph("A2<br/>(40)", styles["header"]),
            Paragraph("A3<br/>(40)", styles["header"]),
            Paragraph("A4<br/>(40)", styles["header"]),
            Paragraph("A5<br/>(20)", styles["header"]),
            Paragraph("A6<br/>(20)", styles["header"]),
            Paragraph("Total<br/>(200)", styles["header"]),
            Paragraph("%", styles["header"]),
        ]
    ]
    sorted_df = df.sort_values(by="roll_no").reset_index(drop=True)
    for _, r in sorted_df.iterrows():
        roster_rows.append(
            [
                Paragraph(str(r["roll_no"]), styles["cell"]),
                Paragraph(str(r["name"]), styles["cell"]),
                *[_format_cell_display(r, c) for c in ASSESSMENT_ORDER],
                str(r["total_marks"]),
                f"{r['percentage']}%",
            ]
        )

    roster_table = Table(
        roster_rows,
        colWidths=[70, 215, 50, 50, 50, 50, 50, 50, 70, 70],
        repeatRows=1,
    )
    roster_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), FOREST_GREEN),
                ("ALIGN", (2, 1), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("GRID", (0, 0), (-1, -1), 0.4, BORDER_GREY),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_GREY]),
                ("FONTSIZE", (2, 1), (-1, -1), 8),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(roster_table)

    doc.build(elements)
    pdf_bytes = buffer.getvalue()
    if save_path:
        os.makedirs(os.path.dirname(save_path), exist_ok=True)
        with open(save_path, "wb") as f:
            f.write(pdf_bytes)
    return pdf_bytes


def generate_student_report_pdf(
    profile: Dict[str, Any],
    metadata: Dict[str, Any],
    save_path: Optional[str] = None,
) -> bytes:
    """Generates an Individual Student Academic Report PDF using ReportLab."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=40,
        rightMargin=40,
        topMargin=40,
        bottomMargin=40,
    )
    styles = _build_styles()
    elements = []

    elements.append(Paragraph("Markly — Individual Student Report", styles["title"]))
    elements.append(Spacer(1, 3))
    sub_line = (
        f"{metadata.get('college', 'College of Engineering Chengannur')} • "
        f"{metadata.get('branch', 'B Tech EEE')} • "
        f"{metadata.get('semester', 'Semester 1')}"
    )
    elements.append(Paragraph(sub_line, styles["subtitle"]))
    elements.append(Spacer(1, 12))

    info_rows = [
        ["Roll Number", profile["roll_no"], "Student Name", Paragraph(profile["name"], styles["cell"])],
        ["Total Marks", f"{profile['total_marks']} / {profile['max_total']}", "Percentage", f"{profile['percentage']}%"],
        ["Individual Class Rank", f"#{profile['rank']} of {profile['total_students']}", "Class Average", f"{profile['class_avg_pct']}%"],
    ]
    info_table = Table(info_rows, colWidths=[115, 145, 115, 155])
    info_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), LIGHT_GREY),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER_GREY),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(info_table)
    elements.append(Spacer(1, 14))

    elements.append(Paragraph("Assessment-Wise Marks (A1–A6 Separate)", styles["h2"]))
    ass_rows = [
        [
            Paragraph("Assessment", styles["header"]),
            Paragraph("Subject", styles["header"]),
            Paragraph("Marks Obtained", styles["header"]),
            Paragraph("Max Marks", styles["header"]),
            Paragraph("Percentage", styles["header"]),
            Paragraph("Class Avg", styles["header"]),
            Paragraph("Status", styles["header"]),
        ]
    ]
    for a in profile["assessments"]:
        ass_rows.append(
            [
                a["code"],
                a["subject_code"],
                str(a["raw_value"]),
                str(a["max_marks"]),
                f"{a['percentage']}%" if a["status"] == "PRESENT" else "—",
                str(a["class_avg"]),
                a["status"],
            ]
        )
    ass_table = Table(ass_rows, colWidths=[70, 80, 85, 70, 75, 75, 75])
    ass_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), FOREST_GREEN),
                ("ALIGN", (0, 1), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER_GREY),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_GREY]),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(ass_table)
    elements.append(Spacer(1, 14))

    elements.append(Paragraph("Subject-Wise Performance", styles["h2"]))
    sub_rows = [
        [
            Paragraph("Code", styles["header"]),
            Paragraph("Subject Name", styles["header"]),
            Paragraph("Obtained", styles["header"]),
            Paragraph("Max", styles["header"]),
            Paragraph("Percentage", styles["header"]),
            Paragraph("Class Avg", styles["header"]),
        ]
    ]
    for s in profile["subjects"]:
        sub_rows.append(
            [
                Paragraph(s["code"], styles["cell"]),
                Paragraph(s["name"], styles["cell"]),
                str(s["display_mark"]),
                str(s["max_marks"]),
                f"{s['percentage']}%" if s["status"] == "PRESENT" else s["status"],
                str(s["class_avg"]),
            ]
        )
    sub_table = Table(sub_rows, colWidths=[68, 222, 60, 45, 68, 67])
    sub_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), FOREST_GREEN),
                ("ALIGN", (2, 1), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDER_GREY),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_GREY]),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(sub_table)

    doc.build(elements)
    pdf_bytes = buffer.getvalue()
    if save_path:
        os.makedirs(os.path.dirname(save_path), exist_ok=True)
        with open(save_path, "wb") as f:
            f.write(pdf_bytes)
    return pdf_bytes
