"""
data_processor.py - Data Processing & Validation Engine for Markly.

Responsibilities:
- Parse extracted raw PDF rows into structured Pandas DataFrames.
- Preserve original roll numbers, student names, decimals, 'AB' (Absent), and blank cells.
- Strictly distinguish 'AB' (Absent) from empty/blank cells and numeric 0.
- Validate totals, percentages, bounds, duplicate roll numbers, and missing records.
- Never silently modify incorrect or ambiguous extracted values.
"""

import re
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from modules.pdf_reader import (
    ASSESSMENT_MAX,
    ASSESSMENT_ORDER,
    HEADER_KEYWORDS,
    SUBJECT_DEFINITIONS,
    TOTAL_MAX_MARKS,
)


def is_valid_roll_number(roll: str) -> bool:
    """Checks that a roll number contains digits and is not a name or header word."""
    clean = str(roll or "").strip()
    if len(clean) < 3 or len(clean) > 25:
        return False
    if not re.search(r"\d", clean):
        return False
    normalized = re.sub(r"[^A-Z0-9]", "", clean.upper())
    if normalized in HEADER_KEYWORDS:
        return False
    return bool(re.match(r"^[A-Za-z0-9\-_./]+$", clean))


def is_valid_student_name(name: str) -> bool:
    """Checks that a student name contains letters and no leaked numeric marks."""
    clean = str(name or "").strip()
    if len(clean) < 2:
        return False
    if not re.search(r"[A-Za-z]", clean):
        return False
    if re.search(r"\d", clean):
        return False
    return True


def parse_mark_cell(raw_value: Any) -> Dict[str, Any]:
    """
    Parses a single assessment cell without altering ambiguous data.

    Returns:
        numeric: float or None (None for BLANK/INVALID, 0.0 for AB or numeric 0)
        status: 'PRESENT' | 'AB' | 'BLANK' | 'INVALID'
        display: exact display string ('AB', '', or original numeric string)
    """
    raw_str = "" if raw_value is None else str(raw_value).strip()
    upper = raw_str.upper()

    if raw_str == "" or raw_str.lower() == "nan":
        return {"numeric": None, "status": "BLANK", "display": ""}
    if upper == "AB":
        return {"numeric": 0.0, "status": "AB", "display": "AB"}

    try:
        val = float(raw_str)
        return {"numeric": val, "status": "PRESENT", "display": raw_str}
    except ValueError:
        return {"numeric": None, "status": "INVALID", "display": raw_str}


def parse_source_total(raw_total: str) -> Tuple[Optional[float], Optional[float], bool]:
    """
    Parses PDF total strings such as '127/200' or '74.50/200'.
    Returns (obtained_total, max_total, is_valid).
    """
    clean = str(raw_total or "").strip()
    if not clean:
        return None, None, False

    if "/" in clean:
        parts = [p.strip() for p in clean.split("/", 1)]
        try:
            obtained = float(parts[0])
            max_marks = float(parts[1])
            return obtained, max_marks, True
        except ValueError:
            return None, None, False

    try:
        obtained = float(clean)
        return obtained, None, True
    except ValueError:
        return None, None, False


def parse_source_percentage(raw_pct: str) -> Tuple[Optional[float], bool]:
    """Parses PDF percentage string such as '63.5' or '37.25'."""
    clean = str(raw_pct or "").replace("%", "").strip()
    if not clean:
        return None, False
    try:
        return float(clean), True
    except ValueError:
        return None, False


def _detect_missing_rolls(roll_numbers: List[str]) -> List[str]:
    """Detects sequence gaps in sequential roll numbers (e.g. EE26F01..EE26F46)."""
    if not roll_numbers:
        return []

    prefix_groups: Dict[str, List[Tuple[int, int]]] = {}
    for roll in roll_numbers:
        m = re.match(r"^([A-Za-z]+\d+[A-Za-z]*)(\d+)$", roll)
        # Specifically handle formats like EE26F01 -> prefix EE26F, num 01
        m2 = re.match(r"^(.*?)(\d+)$", roll)
        match = m2 or m
        if match:
            prefix, num_str = match.group(1), match.group(2)
            # For EE26F01, regex (.*?)(\d+)$ matches ('EE', '26')? No, greedy/non-greedy:
            # Better: split at last non-digit boundary
            m_last = re.match(r"^(.*[^\d])(\d+)$", roll)
            if m_last:
                prefix, num_str = m_last.group(1), m_last.group(2)
                prefix_groups.setdefault(prefix, []).append((int(num_str), len(num_str)))

    missing: List[str] = []
    if not prefix_groups:
        return missing

    main_prefix = max(prefix_groups, key=lambda k: len(prefix_groups[k]))
    items = prefix_groups[main_prefix]
    if len(items) < 3:
        return missing

    nums = [num for num, _ in items]
    width = max(w for _, w in items)
    for idx in range(min(nums), max(nums) + 1):
        if idx not in nums:
            missing.append(f"{main_prefix}{str(idx).zfill(width)}")
    return missing


def process_and_validate(extraction_result: Dict[str, Any]) -> Dict[str, Any]:
    """
    Parses all extracted raw rows and performs full validation without
    silently altering extracted values.
    """
    raw_rows = extraction_result.get("raw_rows", [])
    metadata = extraction_result.get("metadata", {})
    pymupdf_rolls = extraction_result.get("pymupdf_rolls", [])

    parsed_rows: List[Dict[str, Any]] = []
    errors: List[str] = []
    warnings: List[str] = []
    absent_details: List[Dict[str, str]] = []
    blank_details: List[Dict[str, str]] = []

    roll_counts: Dict[str, int] = {}
    for row in raw_rows:
        r_no = row.get("raw_roll", "").strip()
        if r_no:
            roll_counts[r_no] = roll_counts.get(r_no, 0) + 1

    duplicate_rolls = sorted([r for r, cnt in roll_counts.items() if cnt > 1])
    for dup in duplicate_rolls:
        errors.append(f"Duplicate Roll Number detected: {dup} (appears {roll_counts[dup]} times).")

    for row in raw_rows:
        roll = row.get("raw_roll", "").strip()
        name = row.get("raw_name", "").strip()
        page_num = row.get("source_page", "?")
        row_issues: List[str] = []

        if not is_valid_roll_number(roll):
            msg = f"Page {page_num}: Invalid or missing Roll Number '{roll}' for '{name}'."
            errors.append(msg)
            row_issues.append("Invalid Roll")

        if not is_valid_student_name(name):
            msg = f"Page {page_num}: Invalid or missing Student Name '{name}' for roll '{roll}'."
            errors.append(msg)
            row_issues.append("Invalid Name")

        if roll in duplicate_rolls:
            row_issues.append("Duplicate Roll")

        parsed_assessments: Dict[str, Dict[str, Any]] = {}
        row_absent_cols: List[str] = []
        row_blank_cols: List[str] = []
        has_invalid_cell = False
        calc_sum = 0.0

        for code in ASSESSMENT_ORDER:
            cell_info = parse_mark_cell(row.get(f"raw_{code}", ""))
            parsed_assessments[code] = cell_info
            status = cell_info["status"]
            val = cell_info["numeric"]

            if status == "INVALID":
                has_invalid_cell = True
                msg = f"{roll or '?'} ({name}): Invalid value '{cell_info['display']}' in {code}."
                errors.append(msg)
                row_issues.append(f"{code} Invalid")
            elif status == "AB":
                row_absent_cols.append(code)
            elif status == "BLANK":
                row_blank_cols.append(code)
            elif status == "PRESENT" and val is not None:
                max_allowed = ASSESSMENT_MAX[code]
                if val < 0 or val > max_allowed:
                    msg = (
                        f"{roll} ({name}): {code} mark {val} is out of bounds "
                        f"(expected 0 to {int(max_allowed)})."
                    )
                    errors.append(msg)
                    row_issues.append(f"{code} Out of Bounds")
                calc_sum += val

        if row_absent_cols:
            absent_details.append(
                {
                    "roll_no": roll,
                    "name": name,
                    "assessments": ", ".join(row_absent_cols),
                }
            )
            warnings.append(
                f"{roll} ({name}): Marked AB (Absent) in {', '.join(row_absent_cols)}."
            )

        if row_blank_cols:
            blank_details.append(
                {
                    "roll_no": roll,
                    "name": name,
                    "assessments": ", ".join(row_blank_cols),
                }
            )
            warnings.append(
                f"{roll} ({name}): Blank/empty cell detected in {', '.join(row_blank_cols)} (kept distinct from AB)."
            )

        calc_total = round(calc_sum, 2) if not has_invalid_cell else None
        calc_pct = round((calc_total / TOTAL_MAX_MARKS) * 100.0, 2) if calc_total is not None else None

        src_total, src_max, total_ok = parse_source_total(row.get("raw_total", ""))
        src_pct, pct_ok = parse_source_percentage(row.get("raw_pct", ""))

        # Validate total against original PDF
        if not total_ok or src_total is None:
            errors.append(f"{roll} ({name}): Missing or unreadable Total Marks '{row.get('raw_total', '')}'.")
            row_issues.append("Unreadable Total")
        else:
            if src_max is not None and abs(src_max - TOTAL_MAX_MARKS) > 0.01:
                errors.append(
                    f"{roll} ({name}): Total maximum marks is {src_max}, expected {int(TOTAL_MAX_MARKS)}."
                )
                row_issues.append("Invalid Max Total")
            if calc_total is not None and abs(calc_total - src_total) > 0.05:
                errors.append(
                    f"{roll} ({name}): Extracted Total ({src_total}) does not match "
                    f"sum of A1–A6 ({calc_total})."
                )
                row_issues.append("Total Mismatch")

        # Validate percentage against original PDF
        if not pct_ok or src_pct is None:
            errors.append(f"{roll} ({name}): Missing or unreadable Percentage '{row.get('raw_pct', '')}'.")
            row_issues.append("Unreadable %")
        else:
            if src_pct < 0 or src_pct > 100:
                errors.append(f"{roll} ({name}): Percentage {src_pct}% is out of valid 0–100 range.")
                row_issues.append("% Out of Bounds")
            if calc_pct is not None and abs(calc_pct - src_pct) > 0.1:
                errors.append(
                    f"{roll} ({name}): Extracted Percentage ({src_pct}%) does not match "
                    f"calculated percentage ({calc_pct}%)."
                )
                row_issues.append("% Mismatch")

        # Preserve exact extracted total/pct if readable; never silently overwrite
        display_total = src_total if total_ok and src_total is not None else calc_total
        display_pct = src_pct if pct_ok and src_pct is not None else calc_pct

        if row_issues:
            status_badge = "Error: " + ", ".join(row_issues)
        elif row_absent_cols or row_blank_cols:
            notes = []
            if row_absent_cols:
                notes.append(f"AB: {','.join(row_absent_cols)}")
            if row_blank_cols:
                notes.append(f"Blank: {','.join(row_blank_cols)}")
            status_badge = "Valid (" + "; ".join(notes) + ")"
        else:
            status_badge = "Valid"

        record: Dict[str, Any] = {
            "source_page": page_num,
            "roll_no": roll,
            "name": name,
            "raw_total": row.get("raw_total", ""),
            "raw_pct": row.get("raw_pct", ""),
            "source_total": src_total,
            "source_pct": src_pct,
            "calculated_total": calc_total,
            "calculated_pct": calc_pct,
            "total_marks": display_total,
            "percentage": display_pct,
            "validation_status": status_badge,
            "has_error": len(row_issues) > 0,
            "has_absent": len(row_absent_cols) > 0,
            "has_blank": len(row_blank_cols) > 0,
        }
        for code in ASSESSMENT_ORDER:
            record[f"raw_{code}"] = parsed_assessments[code]["display"]
            record[f"status_{code}"] = parsed_assessments[code]["status"]
            record[f"num_{code}"] = parsed_assessments[code]["numeric"]

        parsed_rows.append(record)

    # Missing student detection
    extracted_rolls = [r["roll_no"] for r in parsed_rows if r["roll_no"]]
    missing_sequence_rolls = _detect_missing_rolls(extracted_rolls)
    for m_roll in missing_sequence_rolls:
        errors.append(f"Missing student record detected in roll sequence: {m_roll}.")

    missing_from_table = [r for r in pymupdf_rolls if r not in set(extracted_rolls)]
    for m_roll in missing_from_table:
        errors.append(f"Roll number {m_roll} found in PDF text but missing from extracted table.")

    reg_count = metadata.get("registered_count")
    if reg_count is not None and len(parsed_rows) != reg_count:
        errors.append(
            f"Record count mismatch: PDF states {reg_count} registered students, "
            f"but extracted {len(parsed_rows)} records."
        )

    if len(parsed_rows) == 0:
        errors.append("No student marks records could be extracted from this PDF.")

    validation = {
        "is_clean": len(errors) == 0,
        "total_records": len(parsed_rows),
        "errors": errors,
        "warnings": warnings,
        "duplicate_rolls": duplicate_rolls,
        "missing_rolls": sorted(set(missing_sequence_rolls + missing_from_table)),
        "absent_details": absent_details,
        "blank_details": blank_details,
    }

    return {
        "parsed_rows": parsed_rows,
        "validation": validation,
        "preview_df": build_preview_dataframe(parsed_rows),
    }


def build_preview_dataframe(parsed_rows: List[Dict[str, Any]]) -> pd.DataFrame:
    """
    Builds a human-readable DataFrame for the editable-looking preview table.
    Keeps A1-A6 as 6 separate columns and preserves AB, Blank (''), and decimal strings.
    """
    preview_records = []
    for r in parsed_rows:
        preview_records.append(
            {
                "Roll Number": r["roll_no"],
                "Student Name": r["name"],
                "A1": r["raw_A1"],
                "A2": r["raw_A2"],
                "A3": r["raw_A3"],
                "A4": r["raw_A4"],
                "A5": r["raw_A5"],
                "A6": r["raw_A6"],
                "Total Marks": str(r["total_marks"]) if r["total_marks"] is not None else str(r["raw_total"]),
                "Percentage": str(r["percentage"]) if r["percentage"] is not None else str(r["raw_pct"]),
                "Validation Status": r["validation_status"],
            }
        )
    return pd.DataFrame(preview_records)


def revalidate_edited_preview(
    edited_df: pd.DataFrame, extraction_result: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Re-runs validation if the user edits cells inside the preview table before confirming.
    Does not touch the source PDF file on disk.
    """
    updated_raw_rows: List[Dict[str, Any]] = []
    for idx, row in edited_df.iterrows():
        raw_total = row.get("Total Marks", "")
        if pd.notna(raw_total) and str(raw_total).strip() != "" and "/" not in str(raw_total):
            raw_total_str = f"{str(raw_total).strip()}/200"
        else:
            raw_total_str = "" if pd.isna(raw_total) else str(raw_total).strip()

        raw_pct = row.get("Percentage", "")
        raw_pct_str = "" if pd.isna(raw_pct) else str(raw_pct).strip()

        updated_raw_rows.append(
            {
                "source_page": idx + 1,
                "source_row": idx + 1,
                "raw_roll": "" if pd.isna(row.get("Roll Number")) else str(row.get("Roll Number")).strip(),
                "raw_name": "" if pd.isna(row.get("Student Name")) else str(row.get("Student Name")).strip(),
                "raw_A1": "" if pd.isna(row.get("A1")) else str(row.get("A1")).strip(),
                "raw_A2": "" if pd.isna(row.get("A2")) else str(row.get("A2")).strip(),
                "raw_A3": "" if pd.isna(row.get("A3")) else str(row.get("A3")).strip(),
                "raw_A4": "" if pd.isna(row.get("A4")) else str(row.get("A4")).strip(),
                "raw_A5": "" if pd.isna(row.get("A5")) else str(row.get("A5")).strip(),
                "raw_A6": "" if pd.isna(row.get("A6")) else str(row.get("A6")).strip(),
                "raw_total": raw_total_str,
                "raw_pct": raw_pct_str,
            }
        )

    modified_extraction = {
        **extraction_result,
        "raw_rows": updated_raw_rows,
    }
    return process_and_validate(modified_extraction)


def build_verified_dataframe(parsed_rows: List[Dict[str, Any]]) -> pd.DataFrame:
    """
    Converts validated/confirmed rows into the clean analytical Pandas DataFrame.

    - A1..A6 remain 6 separate assessment columns (AB = 0.0, BLANK = NaN).
    - Subject scores (GYMAT101, UCEST105, GXCYT122, GMEST103, GXEST104) are computed
      for subject-level analytics while keeping A5 and A6 separate.
    - Competition rank (1, 2, 2, 4) is computed for use ONLY inside selected student profiles.
    - Rows are sorted strictly by Roll Number.
    """
    if not parsed_rows:
        return pd.DataFrame()

    records: List[Dict[str, Any]] = []
    for r in parsed_rows:
        row_data: Dict[str, Any] = {
            "roll_no": r["roll_no"],
            "name": r["name"],
            "total_marks": float(r["total_marks"]) if r["total_marks"] is not None else 0.0,
            "percentage": float(r["percentage"]) if r["percentage"] is not None else 0.0,
            "has_absent": r["has_absent"],
            "has_blank": r["has_blank"],
        }

        for code in ASSESSMENT_ORDER:
            status = r[f"status_{code}"]
            num = r[f"num_{code}"]
            row_data[f"raw_{code}"] = r[f"raw_{code}"]
            row_data[f"status_{code}"] = status
            # AB counts as 0.0; BLANK stays NaN so it is never confused with 0 or AB
            if status == "BLANK" or status == "INVALID":
                row_data[code] = np.nan
            else:
                row_data[code] = float(num) if num is not None else 0.0

        # Compute 5 subject totals for Subject Analysis (A5 & A6 stay separate in A5/A6)
        for sub in SUBJECT_DEFINITIONS:
            sub_code = sub["code"]
            parts = sub["assessments"]
            part_statuses = [row_data[f"status_{p}"] for p in parts]

            if all(s == "BLANK" for s in part_statuses):
                row_data[sub_code] = np.nan
                row_data[f"status_{sub_code}"] = "BLANK"
            elif all(s == "AB" for s in part_statuses):
                row_data[sub_code] = 0.0
                row_data[f"status_{sub_code}"] = "AB"
            else:
                # Sum available numeric parts (treating AB as 0.0, ignoring BLANK if paired)
                total_sub = sum(
                    0.0 if pd.isna(row_data[p]) else float(row_data[p]) for p in parts
                )
                row_data[sub_code] = round(total_sub, 2)
                row_data[f"status_{sub_code}"] = "PRESENT"

        records.append(row_data)

    df = pd.DataFrame(records)
    df["rank"] = df["percentage"].rank(ascending=False, method="min").astype(int)
    df = df.sort_values(by="roll_no").reset_index(drop=True)
    return df
