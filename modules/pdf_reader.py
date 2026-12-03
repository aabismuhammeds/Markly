"""
pdf_reader.py - PDF Marksheet Reader for Markly.

Uses:
- PyMuPDF (fitz) for PDF metadata, page count, text extraction, and roll cross-checking.
- pdfplumber for structured table extraction from the main marksheet pages.

Important rules:
- Only extracts student rows from the main marks tables (stopping at Class Average /
  before summary, below-50%, and chart pages).
- Keeps A5 and A6 as separate assessment columns belonging to GXEST104.
- Preserves raw cell values without silently altering totals, percentages, AB, or blanks.
"""

import io
import re
from typing import Any, Dict, List, Optional, Tuple

try:
    import pymupdf as fitz  # PyMuPDF >= 1.24 (avoids conflict with unrelated PyPI 'fitz' package)
except ImportError:  # pragma: no cover
    import fitz  # PyMuPDF < 1.24
import pdfplumber

ASSESSMENT_ORDER = ["A1", "A2", "A3", "A4", "A5", "A6"]

ASSESSMENT_MAX: Dict[str, float] = {
    "A1": 40.0,
    "A2": 40.0,
    "A3": 40.0,
    "A4": 40.0,
    "A5": 20.0,
    "A6": 20.0,
}

ASSESSMENT_TO_SUBJECT: Dict[str, str] = {
    "A1": "GYMAT101",
    "A2": "UCEST105",
    "A3": "GXCYT122",
    "A4": "GMEST103",
    "A5": "GXEST104",
    "A6": "GXEST104",
}

SUBJECT_DEFINITIONS: List[Dict[str, Any]] = [
    {
        "code": "GYMAT101",
        "name": "Mathematics for Electrical Science and Physical Science - 1",
        "assessments": ["A1"],
        "max_marks": 40.0,
    },
    {
        "code": "UCEST105",
        "name": "Algorithmic Thinking with Python",
        "assessments": ["A2"],
        "max_marks": 40.0,
    },
    {
        "code": "GXCYT122",
        "name": "Chemistry for Information Science and Electrical Science",
        "assessments": ["A3"],
        "max_marks": 40.0,
    },
    {
        "code": "GMEST103",
        "name": "Engineering Graphics and Computer Aided Drawing",
        "assessments": ["A4"],
        "max_marks": 40.0,
    },
    {
        "code": "GXEST104",
        "name": "Introduction to Electrical and Electronics Engineering",
        "assessments": ["A5", "A6"],
        "max_marks": 40.0,
    },
]

TOTAL_MAX_MARKS = 200.0

SUMMARY_PAGE_MARKERS = (
    "list of students below 50%",
    "no. of students registered",
    "course wise pass percentage",
    "course wise failure count",
    "overall pass vs fail ratio",
)

HEADER_KEYWORDS = {"ROLL", "ROLL NO", "ROLL NO.", "NAME", "TOTAL", "%", "A1", "A2", "A3", "A4", "A5", "A6"}


def _read_pdf_bytes(source: Any) -> bytes:
    """Reads PDF bytes from a file path, bytes object, or file-like upload object."""
    if isinstance(source, (bytes, bytearray)):
        return bytes(source)
    if isinstance(source, str):
        with open(source, "rb") as f:
            return f.read()
    # Streamlit UploadedFile or BytesIO
    if hasattr(source, "seek"):
        source.seek(0)
    data = source.read()
    if hasattr(source, "seek"):
        source.seek(0)
    return data


def _clean_cell(value: Any) -> str:
    """Converts a pdfplumber table cell into a clean string without modifying numbers."""
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def _is_header_or_max_row(row: List[str]) -> bool:
    """Detects marksheet header rows (Roll No./Name/Courses, A1..A6, 40..20)."""
    cells = [_clean_cell(c).upper() for c in row]
    first = cells[0] if cells else ""
    second = cells[1] if len(cells) > 1 else ""

    if first in {"ROLL NO.", "ROLL NO", "ROLL"} or second == "NAME":
        return True
    if any(c in {"A1", "A2", "A3", "A4", "A5", "A6"} for c in cells):
        return True
    # Max marks row: ['', '', '40', '40', '40', '40', '20', '20', '', '']
    if not first and not second and "40" in cells and "20" in cells:
        return True
    return False


def _is_summary_page_text(page_text: str) -> bool:
    """Checks whether PyMuPDF page text belongs to summary/chart pages rather than main marks."""
    lowered = page_text.lower()
    return any(marker in lowered for marker in SUMMARY_PAGE_MARKERS)


def extract_pdf_metadata(pdf_bytes: bytes) -> Tuple[int, Dict[str, Any]]:
    """
    Uses PyMuPDF to extract page count, institution/semester metadata,
    and optional registered student count from summary pages (for completeness checks).
    """
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    page_count = len(doc)

    metadata: Dict[str, Any] = {
        "college": "College of Engineering Chengannur",
        "department": "EEE",
        "branch": "B Tech in Electrical And Electronics Engg",
        "semester": "Semester 1",
        "academic_year": "2026-27",
        "registered_count": None,
        "pdf_class_averages": {},
    }

    if page_count > 0:
        page1_text = doc[0].get_text("text")

        college_match = re.search(r"(College of Engineering[^\n]*)", page1_text, re.IGNORECASE)
        if college_match:
            metadata["college"] = college_match.group(1).strip()

        dept_match = re.search(
            r"Statement of Internal Assessment Marks\s*\n\s*([A-Za-z &]+)",
            page1_text,
            re.IGNORECASE,
        )
        if dept_match and len(dept_match.group(1).strip()) >= 2:
            metadata["department"] = dept_match.group(1).strip()

        branch_match = re.search(r"Branch:\s*([^\n]+)", page1_text, re.IGNORECASE)
        if branch_match:
            metadata["branch"] = branch_match.group(1).strip()

        sem_match = re.search(r"Semester:\s*([^\n]+)", page1_text, re.IGNORECASE)
        if sem_match:
            metadata["semester"] = sem_match.group(1).strip()

        year_match = re.search(r"Academic Year:\s*([\d\-]+)", page1_text, re.IGNORECASE)
        if year_match:
            metadata["academic_year"] = year_match.group(1).strip()

    # Check summary pages only for expected registered student count (never for student rows)
    for page in doc:
        text = page.get_text("text")
        reg_match = re.search(r"No\.\s*of\s*students\s*registered\s*\n?\s*(\d+)", text, re.IGNORECASE)
        if reg_match:
            metadata["registered_count"] = int(reg_match.group(1))
            break

    doc.close()
    return page_count, metadata


def _collect_pymupdf_roll_tokens(pdf_bytes: bytes, page_indices: List[int]) -> List[str]:
    """
    Uses PyMuPDF text extraction on the main marksheet pages to find roll-number-like
    tokens at the left column for cross-checking against pdfplumber table extraction.
    """
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    found_rolls: List[str] = []

    for p_idx in page_indices:
        if p_idx < 0 or p_idx >= len(doc):
            continue
        page = doc[p_idx]
        words = page.get_text("words")
        # Stop before Class Average if present on this page
        avg_y = min(
            [w[1] for w in words if "average" in w[4].lower() and w[0] < 200],
            default=9999.0,
        )
        for w in words:
            if w[1] >= avg_y:
                continue
            token = w[4].strip()
            # Left column roll candidate: x0 < 100, alphanumeric with at least one digit
            if w[0] < 100 and re.match(r"^[A-Za-z]{1,6}\d{2,}[A-Za-z0-9]*$", token):
                if token.upper() not in HEADER_KEYWORDS and token not in found_rolls:
                    found_rolls.append(token)

    doc.close()
    return found_rolls


def extract_marksheet(source: Any, filename: str = "uploaded.pdf") -> Dict[str, Any]:
    """
    Extracts student marks rows and metadata from a college marksheet PDF.

    Combines PyMuPDF (page count, metadata, page classification, roll cross-check)
    and pdfplumber (exact cell/table extraction across main marks tables).
    """
    pdf_bytes = _read_pdf_bytes(source)
    page_count, metadata = extract_pdf_metadata(pdf_bytes)

    raw_rows: List[Dict[str, Any]] = []
    main_table_pages: List[int] = []
    main_table_started = False
    main_table_finished = False

    # Open PyMuPDF doc alongside pdfplumber for per-page text classification
    fitz_doc = fitz.open(stream=pdf_bytes, filetype="pdf")

    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        for page_idx, page in enumerate(pdf.pages):
            if main_table_finished:
                break

            page_text = fitz_doc[page_idx].get_text("text") if page_idx < len(fitz_doc) else ""
            if main_table_started and _is_summary_page_text(page_text):
                # Reached summary / chart pages (e.g. pages 4-7)
                break

            tables = page.extract_tables() or []
            page_had_main_rows = False

            for table in tables:
                if main_table_finished:
                    break
                if not table:
                    continue

                # Main marks table has 10 columns:
                # [Roll No., Name, A1, A2, A3, A4, A5, A6, Total, %]
                col_count = max(len(r) for r in table if r)
                if col_count < 10:
                    continue

                for row_idx, raw_row in enumerate(table):
                    cells = [_clean_cell(c) for c in raw_row]
                    if len(cells) < 10:
                        cells = cells + [""] * (10 - len(cells))

                    first_cell = cells[0]
                    first_upper = first_cell.upper()

                    # Skip completely empty rows
                    if not any(cells):
                        continue

                    # Skip header rows and max marks row
                    if _is_header_or_max_row(cells):
                        main_table_started = True
                        continue

                    # Check for Class Average footer row (marks end of main marksheet)
                    if "CLASS AVERAGE" in first_upper:
                        for idx, code in enumerate(ASSESSMENT_ORDER, start=2):
                            if cells[idx]:
                                metadata["pdf_class_averages"][code] = cells[idx]
                        main_table_finished = True
                        break

                    # Skip signature block if somehow included
                    if "NAME AND SIGNATURE" in first_upper:
                        main_table_finished = True
                        break

                    main_table_started = True
                    page_had_main_rows = True

                    raw_rows.append(
                        {
                            "source_page": page_idx + 1,
                            "source_row": row_idx + 1,
                            "raw_roll": cells[0],
                            "raw_name": cells[1],
                            "raw_A1": cells[2],
                            "raw_A2": cells[3],
                            "raw_A3": cells[4],
                            "raw_A4": cells[5],
                            "raw_A5": cells[6],
                            "raw_A6": cells[7],
                            "raw_total": cells[8],
                            "raw_pct": cells[9],
                        }
                    )

            if page_had_main_rows:
                main_table_pages.append(page_idx + 1)

    fitz_doc.close()

    pymupdf_rolls = _collect_pymupdf_roll_tokens(
        pdf_bytes, [p - 1 for p in main_table_pages]
    )

    return {
        "filename": filename,
        "page_count": page_count,
        "pages_scanned": main_table_pages,
        "metadata": metadata,
        "raw_rows": raw_rows,
        "pymupdf_rolls": pymupdf_rolls,
    }
