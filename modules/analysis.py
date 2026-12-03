"""
analysis.py - Academic Analytics & Matplotlib Chart Engine for Markly.

Provides:
- Dashboard KPIs & overall class topper detection (tie-aware).
- Separate assessment-wise analytics for A1-A6 (never merging A5 and A6).
- Subject-wise averages, highest marks, and tie-aware subject toppers.
- Student search & individual student profile (rank is exposed ONLY here).
- Minimalist white & forest-green Matplotlib charts.

Exclusions enforced by design:
- No ranking leaderboards, Top-N lists, grade distributions, or fail reports.
"""

from typing import Any, Dict, List, Optional

import matplotlib.pyplot as plt
import pandas as pd

from modules.pdf_reader import (
    ASSESSMENT_MAX,
    ASSESSMENT_ORDER,
    ASSESSMENT_TO_SUBJECT,
    SUBJECT_DEFINITIONS,
    TOTAL_MAX_MARKS,
)

# Forest Green & Minimalist Academic Palette
FOREST_DARK = "#1B4332"
FOREST_MID = "#2D6A4F"
FOREST_LIGHT = "#52B788"
FOREST_PALE = "#B7E4C7"
SLATE_TEXT = "#111827"
SLATE_MUTED = "#6B7280"
GRID_GREY = "#E5E7EB"


def get_dashboard_summary(df: pd.DataFrame) -> Dict[str, Any]:
    """Calculates class-level summary metrics and tie-aware overall class topper(s)."""
    if df.empty:
        return {
            "total_students": 0,
            "num_subjects": len(SUBJECT_DEFINITIONS),
            "num_assessments": len(ASSESSMENT_ORDER),
            "class_avg_marks": 0.0,
            "class_avg_pct": 0.0,
            "highest_total": 0.0,
            "highest_pct": 0.0,
            "toppers": [],
        }

    max_total = df["total_marks"].max()
    topper_rows = df[df["total_marks"] == max_total].sort_values(by="roll_no")
    toppers = [
        {
            "roll_no": row["roll_no"],
            "name": row["name"],
            "total_marks": round(float(row["total_marks"]), 2),
            "percentage": round(float(row["percentage"]), 2),
        }
        for _, row in topper_rows.iterrows()
    ]

    return {
        "total_students": int(len(df)),
        "num_subjects": len(SUBJECT_DEFINITIONS),
        "num_assessments": len(ASSESSMENT_ORDER),
        "class_avg_marks": round(float(df["total_marks"].mean()), 2),
        "class_avg_pct": round(float(df["percentage"].mean()), 2),
        "highest_total": round(float(max_total), 2),
        "highest_pct": round(float(df["percentage"].max()), 2),
        "toppers": toppers,
    }


def get_assessment_averages(df: pd.DataFrame) -> pd.DataFrame:
    """
    Computes statistics for each of the 6 assessments (A1..A6) separately.
    A5 and A6 (both belonging to GXEST104) are never combined here.
    """
    rows: List[Dict[str, Any]] = []
    for code in ASSESSMENT_ORDER:
        max_m = ASSESSMENT_MAX[code]
        sub_code = ASSESSMENT_TO_SUBJECT[code]
        if df.empty or code not in df.columns:
            rows.append(
                {
                    "Assessment": code,
                    "Subject": sub_code,
                    "Max Marks": int(max_m),
                    "Average Marks": 0.0,
                    "Average (%)": 0.0,
                    "Highest Mark": 0.0,
                    "Evaluated": 0,
                    "Absent (AB)": 0,
                    "Blank": 0,
                }
            )
            continue

        series = df[code].dropna()
        avg_m = round(float(series.mean()), 2) if not series.empty else 0.0
        avg_pct = round((avg_m / max_m) * 100.0, 2) if max_m > 0 else 0.0
        high_m = round(float(series.max()), 2) if not series.empty else 0.0

        status_col = f"status_{code}"
        ab_count = int((df[status_col] == "AB").sum()) if status_col in df.columns else 0
        blank_count = int((df[status_col] == "BLANK").sum()) if status_col in df.columns else 0

        rows.append(
            {
                "Assessment": code,
                "Subject": sub_code,
                "Max Marks": int(max_m),
                "Average Marks": avg_m,
                "Average (%)": avg_pct,
                "Highest Mark": high_m,
                "Evaluated": int(len(series)),
                "Absent (AB)": ab_count,
                "Blank": blank_count,
            }
        )

    return pd.DataFrame(rows)


def get_subject_analyses(df: pd.DataFrame) -> List[Dict[str, Any]]:
    """
    Computes subject-level averages, highest marks, and tie-aware subject toppers
    for all 5 semester subjects.
    """
    analyses: List[Dict[str, Any]] = []
    for sub in SUBJECT_DEFINITIONS:
        code = sub["code"]
        max_m = sub["max_marks"]

        if df.empty or code not in df.columns:
            analyses.append(
                {
                    "code": code,
                    "name": sub["name"],
                    "assessments": sub["assessments"],
                    "max_marks": max_m,
                    "average_marks": 0.0,
                    "average_pct": 0.0,
                    "highest_marks": 0.0,
                    "evaluated_count": 0,
                    "absent_count": 0,
                    "blank_count": 0,
                    "toppers": [],
                }
            )
            continue

        valid_series = df[code].dropna()
        avg_m = round(float(valid_series.mean()), 2) if not valid_series.empty else 0.0
        avg_pct = round((avg_m / max_m) * 100.0, 2) if max_m > 0 else 0.0
        highest_m = round(float(valid_series.max()), 2) if not valid_series.empty else 0.0

        toppers_df = df[df[code] == valid_series.max()].sort_values(by="roll_no") if not valid_series.empty else df.iloc[0:0]
        toppers = [
            {
                "roll_no": row["roll_no"],
                "name": row["name"],
                "marks": round(float(row[code]), 2),
                "percentage": round((float(row[code]) / max_m) * 100.0, 2),
            }
            for _, row in toppers_df.iterrows()
        ]

        status_col = f"status_{code}"
        ab_count = int((df[status_col] == "AB").sum()) if status_col in df.columns else 0
        blank_count = int((df[status_col] == "BLANK").sum()) if status_col in df.columns else 0

        analyses.append(
            {
                "code": code,
                "name": sub["name"],
                "assessments": sub["assessments"],
                "max_marks": max_m,
                "average_marks": avg_m,
                "average_pct": avg_pct,
                "highest_marks": highest_m,
                "evaluated_count": int(len(valid_series)),
                "absent_count": ab_count,
                "blank_count": blank_count,
                "toppers": toppers,
            }
        )

    return analyses


def search_students(df: pd.DataFrame, query: str = "") -> pd.DataFrame:
    """
    Searches students by roll number or name, sorted strictly by roll number.
    Never includes rank in directory/search listings.
    """
    if df.empty:
        return pd.DataFrame(columns=["roll_no", "name", "total_marks", "percentage"])

    sorted_df = df.sort_values(by="roll_no").reset_index(drop=True)
    clean_q = query.strip().lower()
    if clean_q:
        mask = (
            sorted_df["roll_no"].str.lower().str.contains(clean_q, na=False)
            | sorted_df["name"].str.lower().str.contains(clean_q, na=False)
        )
        sorted_df = sorted_df[mask]

    return sorted_df[["roll_no", "name", "total_marks", "percentage"]].reset_index(drop=True)


def get_student_analysis(df: pd.DataFrame, roll_no: str) -> Optional[Dict[str, Any]]:
    """
    Returns full academic analysis for a single selected student.
    This is the ONLY place where individual class rank is exposed.
    """
    if df.empty:
        return None

    matched = df[df["roll_no"] == roll_no]
    if matched.empty:
        return None

    row = matched.iloc[0]
    class_avg_pct = round(float(df["percentage"].mean()), 2)

    assessments: List[Dict[str, Any]] = []
    for code in ASSESSMENT_ORDER:
        max_m = ASSESSMENT_MAX[code]
        status = row.get(f"status_{code}", "PRESENT")
        raw_val = row.get(f"raw_{code}", "")
        num_val = row.get(code)
        class_avg_a = round(float(df[code].dropna().mean()), 2) if not df[code].dropna().empty else 0.0

        if status == "BLANK":
            display_score = "Blank"
            pct = 0.0
        elif status == "AB":
            display_score = "AB"
            pct = 0.0
        else:
            display_score = raw_val if raw_val else str(num_val)
            pct = round((float(num_val) / max_m) * 100.0, 2) if pd.notna(num_val) else 0.0

        assessments.append(
            {
                "code": code,
                "subject_code": ASSESSMENT_TO_SUBJECT[code],
                "max_marks": int(max_m),
                "raw_value": display_score,
                "numeric_value": None if pd.isna(num_val) else float(num_val),
                "status": status,
                "percentage": pct,
                "class_avg": class_avg_a,
            }
        )

    subjects: List[Dict[str, Any]] = []
    for sub in SUBJECT_DEFINITIONS:
        sub_code = sub["code"]
        max_m = sub["max_marks"]
        sub_status = row.get(f"status_{sub_code}", "PRESENT")
        sub_mark = row.get(sub_code)
        sub_avg = round(float(df[sub_code].dropna().mean()), 2) if not df[sub_code].dropna().empty else 0.0

        if sub_status == "BLANK" or pd.isna(sub_mark):
            mark_num = 0.0
            display_mark = "Blank"
            pct = 0.0
        elif sub_status == "AB":
            mark_num = 0.0
            display_mark = "AB"
            pct = 0.0
        else:
            mark_num = round(float(sub_mark), 2)
            display_mark = str(mark_num)
            pct = round((mark_num / max_m) * 100.0, 2)

        subjects.append(
            {
                "code": sub_code,
                "name": sub["name"],
                "assessments": ", ".join(sub["assessments"]),
                "marks": mark_num,
                "display_mark": display_mark,
                "max_marks": int(max_m),
                "percentage": pct,
                "status": sub_status,
                "class_avg": sub_avg,
            }
        )

    return {
        "roll_no": row["roll_no"],
        "name": row["name"],
        "rank": int(row["rank"]),
        "total_students": int(len(df)),
        "total_marks": round(float(row["total_marks"]), 2),
        "max_total": int(TOTAL_MAX_MARKS),
        "percentage": round(float(row["percentage"]), 2),
        "class_avg_pct": class_avg_pct,
        "assessments": assessments,
        "subjects": subjects,
    }


def _style_matplotlib_ax(ax: plt.Axes, title: str, ylabel: str) -> None:
    """Applies clean minimalist white & forest-green styling to a Matplotlib axis."""
    ax.set_facecolor("#FFFFFF")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(GRID_GREY)
    ax.spines["bottom"].set_color(GRID_GREY)
    ax.yaxis.grid(True, linestyle="--", linewidth=0.7, color=GRID_GREY, alpha=0.9)
    ax.set_axisbelow(True)
    ax.set_title(title, fontsize=12, fontweight="bold", color=SLATE_TEXT, loc="left", pad=12)
    ax.set_ylabel(ylabel, fontsize=9.5, color=SLATE_MUTED)
    ax.tick_params(colors=SLATE_TEXT, labelsize=9)


def plot_subject_averages(subject_analyses: List[Dict[str, Any]]) -> plt.Figure:
    """Creates a clean Matplotlib bar chart for subject-wise average percentages."""
    fig, ax = plt.subplots(figsize=(6.8, 3.6), dpi=150)
    fig.patch.set_facecolor("#FFFFFF")

    codes = [s["code"] for s in subject_analyses]
    avgs = [s["average_pct"] for s in subject_analyses]

    bars = ax.bar(codes, avgs, color=FOREST_DARK, width=0.52, edgecolor="none")
    _style_matplotlib_ax(ax, "Subject-Wise Class Average (%)", "Average (%)")
    ax.set_ylim(0, 105)

    for bar, val in zip(bars, avgs):
        ax.text(
            bar.get_x() + bar.get_width() / 2.0,
            bar.get_height() + 2.0,
            f"{val:.1f}%",
            ha="center",
            va="bottom",
            fontsize=8.5,
            fontweight="bold",
            color=FOREST_DARK,
        )

    fig.tight_layout()
    return fig


def plot_assessment_averages(assessment_df: pd.DataFrame) -> plt.Figure:
    """Creates a Matplotlib bar chart for A1-A6 assessment averages (%)."""
    fig, ax = plt.subplots(figsize=(6.8, 3.6), dpi=150)
    fig.patch.set_facecolor("#FFFFFF")

    labels = [
        f"{row['Assessment']}\n(/{row['Max Marks']})"
        for _, row in assessment_df.iterrows()
    ]
    pcts = list(assessment_df["Average (%)"])
    avgs = list(assessment_df["Average Marks"])
    maxes = list(assessment_df["Max Marks"])

    bars = ax.bar(labels, pcts, color=FOREST_MID, width=0.52)
    _style_matplotlib_ax(ax, "Assessment-Wise Average (A1–A6 Separate)", "Average (%)")
    ax.set_ylim(0, 108)

    for bar, pct, avg_m, max_m in zip(bars, pcts, avgs, maxes):
        ax.text(
            bar.get_x() + bar.get_width() / 2.0,
            bar.get_height() + 2.0,
            f"{avg_m:.1f}/{max_m}\n({pct:.1f}%)",
            ha="center",
            va="bottom",
            fontsize=7.8,
            fontweight="bold",
            color=FOREST_DARK,
        )

    fig.tight_layout()
    return fig


def plot_subject_avg_vs_highest(subject_analyses: List[Dict[str, Any]]) -> plt.Figure:
    """Creates a grouped Matplotlib bar chart comparing Subject Average vs Highest Mark."""
    fig, ax = plt.subplots(figsize=(7.2, 3.8), dpi=150)
    fig.patch.set_facecolor("#FFFFFF")

    codes = [s["code"] for s in subject_analyses]
    avgs = [s["average_marks"] for s in subject_analyses]
    highs = [s["highest_marks"] for s in subject_analyses]

    x = list(range(len(codes)))
    width = 0.34

    bars_avg = ax.bar([i - width / 2 for i in x], avgs, width=width, label="Class Average", color=FOREST_LIGHT)
    bars_high = ax.bar([i + width / 2 for i in x], highs, width=width, label="Highest Mark", color=FOREST_DARK)

    _style_matplotlib_ax(ax, "Subject Average vs Highest Marks (out of 40)", "Marks")
    ax.set_xticks(x)
    ax.set_xticklabels(codes)
    ax.set_ylim(0, 46)
    ax.legend(frameon=False, fontsize=9, loc="upper right")

    for bar in bars_avg:
        h = bar.get_height()
        ax.text(bar.get_x() + bar.get_width() / 2.0, h + 0.7, f"{h:.1f}", ha="center", va="bottom", fontsize=8, color=FOREST_MID, fontweight="bold")
    for bar in bars_high:
        h = bar.get_height()
        ax.text(bar.get_x() + bar.get_width() / 2.0, h + 0.7, f"{h:.1f}", ha="center", va="bottom", fontsize=8, color=FOREST_DARK, fontweight="bold")

    fig.tight_layout()
    return fig


def plot_student_vs_class(student_profile: Dict[str, Any]) -> plt.Figure:
    """Creates a grouped Matplotlib chart comparing an individual student to class average per subject."""
    fig, ax = plt.subplots(figsize=(7.0, 3.6), dpi=150)
    fig.patch.set_facecolor("#FFFFFF")

    subjects = student_profile["subjects"]
    codes = [s["code"] for s in subjects]
    student_marks = [s["marks"] for s in subjects]
    class_avgs = [s["class_avg"] for s in subjects]

    x = list(range(len(codes)))
    width = 0.34

    bars_s = ax.bar([i - width / 2 for i in x], student_marks, width=width, label="Student Score", color=FOREST_DARK)
    bars_c = ax.bar([i + width / 2 for i in x], class_avgs, width=width, label="Class Average", color=FOREST_PALE, edgecolor=FOREST_MID, linewidth=0.8)

    _style_matplotlib_ax(ax, "Subject Performance vs Class Average (out of 40)", "Marks")
    ax.set_xticks(x)
    ax.set_xticklabels(codes)
    ax.set_ylim(0, 46)
    ax.legend(frameon=False, fontsize=9, loc="upper right")

    for bar in bars_s:
        h = bar.get_height()
        ax.text(bar.get_x() + bar.get_width() / 2.0, h + 0.7, f"{h:.1f}", ha="center", va="bottom", fontsize=8, color=FOREST_DARK, fontweight="bold")
    for bar in bars_c:
        h = bar.get_height()
        ax.text(bar.get_x() + bar.get_width() / 2.0, h + 0.7, f"{h:.1f}", ha="center", va="bottom", fontsize=8, color=SLATE_MUTED)

    fig.tight_layout()
    return fig
