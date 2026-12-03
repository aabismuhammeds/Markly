"""
app.py - Markly ("Academic Analytics, Simplified.")

Simple Python-first Streamlit application for PDF-based college marksheet analytics.
Design: White background, Light Grey (#F4F6F5) sections, Simple Green (#1B4332) accent.
"""

import html
import os
import re
from typing import Any, Dict

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from modules.analysis import (
    get_assessment_averages,
    get_dashboard_summary,
    get_student_analysis,
    get_subject_analyses,
    plot_assessment_averages,
    plot_student_vs_class,
    plot_subject_averages,
    plot_subject_avg_vs_highest,
    search_students,
)
from modules.data_processor import (
    build_verified_dataframe,
    process_and_validate,
    revalidate_edited_preview,
)
from modules.pdf_reader import extract_marksheet
from modules.reports import generate_class_report_pdf, generate_student_report_pdf

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOADS_DIR = os.path.join(BASE_DIR, "uploads")
REPORTS_DIR = os.path.join(BASE_DIR, "reports")
FAVICON_PATH = os.path.join(BASE_DIR, "assets", "favicon.png")
REFERENCE_PDF_PATH = os.path.abspath(
    os.path.join(BASE_DIR, "..", "data", "S1 F FIRST SERIES MARKS.pdf")
)

st.set_page_config(
    page_title="Markly • Academic Analytics, Simplified.",
    page_icon=FAVICON_PATH if os.path.exists(FAVICON_PATH) else "📊",
    layout="wide",
    initial_sidebar_state="expanded",
)


def inject_minimalist_css() -> None:
    """Applies clean white, light grey, and simple green styling."""
    st.markdown(
        """
        <style>
        :root {
            --forest: #1B4332;
            --forest-mid: #2D6A4F;
            --forest-tint: #E9F5EE;
            --forest-border: #B7E4C7;
            --bg-white: #FFFFFF;
            --bg-grey: #F4F6F5;
            --border-grey: #E5E7EB;
            --text-dark: #111827;
            --text-muted: #6B7280;
        }

        html, body, .stApp {
            background-color: var(--bg-white) !important;
            color: var(--text-dark) !important;
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif !important;
        }

        section[data-testid="stSidebar"] {
            background-color: var(--bg-grey) !important;
            border-right: 1px solid var(--border-grey) !important;
        }

        .mn-header {
            border-bottom: 1px solid var(--border-grey);
            padding-bottom: 14px;
            margin-bottom: 22px;
        }
        .mn-title {
            margin: 0;
            font-size: 1.75rem;
            font-weight: 700;
            color: var(--text-dark);
            letter-spacing: -0.02em;
        }
        .mn-subtitle {
            margin: 4px 0 0 0;
            font-size: 0.92rem;
            color: var(--text-muted);
        }

        .mn-card {
            background: var(--bg-white);
            border: 1px solid var(--border-grey);
            border-top: 3px solid var(--forest);
            border-radius: 10px;
            padding: 16px 18px;
            margin-bottom: 12px;
        }
        .mn-card-grey {
            background: var(--bg-grey);
            border: 1px solid var(--border-grey);
            border-radius: 10px;
            padding: 18px 20px;
            margin-bottom: 14px;
        }
        .mn-card-green {
            background: var(--forest-tint);
            border: 1px solid var(--forest-border);
            border-left: 4px solid var(--forest);
            border-radius: 10px;
            padding: 18px 20px;
            margin-bottom: 14px;
        }
        .mn-kpi-label {
            font-size: 0.76rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: var(--text-muted);
            margin-bottom: 6px;
        }
        .mn-kpi-value {
            font-size: 1.65rem;
            font-weight: 700;
            color: var(--forest);
            line-height: 1.2;
        }
        .mn-kpi-sub {
            font-size: 0.82rem;
            color: var(--text-muted);
            margin-top: 4px;
        }
        .mn-mono {
            font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
            font-weight: 600;
            color: var(--forest);
        }
        .mn-badge {
            display: inline-block;
            padding: 3px 10px;
            border-radius: 999px;
            font-size: 0.74rem;
            font-weight: 600;
            background: var(--forest-tint);
            color: var(--forest);
            border: 1px solid var(--forest-border);
        }
        .mn-badge-warn {
            display: inline-block;
            padding: 3px 10px;
            border-radius: 999px;
            font-size: 0.74rem;
            font-weight: 600;
            background: #FEF3C7;
            color: #92400E;
            border: 1px solid #FDE68A;
        }
        .mn-badge-err {
            display: inline-block;
            padding: 3px 10px;
            border-radius: 999px;
            font-size: 0.74rem;
            font-weight: 600;
            background: #FEE2E2;
            color: #991B1B;
            border: 1px solid #FECACA;
        }
        .stButton > button[kind="primary"] {
            background-color: var(--forest) !important;
            border-color: var(--forest) !important;
            color: #FFFFFF !important;
        }
        .stButton > button[kind="primary"]:hover {
            background-color: var(--forest-mid) !important;
            border-color: var(--forest-mid) !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(label: str, value: str, sub: str = "") -> None:
    """Renders a clean minimalist metric card."""
    safe_label = html.escape(str(label))
    safe_value = html.escape(str(value))
    safe_sub = html.escape(str(sub))
    st.markdown(
        f"""
        <div class="mn-card">
            <div class="mn-kpi-label">{safe_label}</div>
            <div class="mn-kpi-value">{safe_value}</div>
            <div class="mn-kpi-sub">{safe_sub}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_page_header(title: str, subtitle: str) -> None:
    """Renders a consistent header for each view."""
    st.markdown(
        f"""
        <div class="mn-header">
            <h1 class="mn-title">{html.escape(title)}</h1>
            <p class="mn-subtitle">{html.escape(subtitle)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _save_uploaded_pdf(filename: str, pdf_bytes: bytes) -> str:
    """Saves a copy of the uploaded PDF inside uploads/ using a safe filename."""
    os.makedirs(UPLOADS_DIR, exist_ok=True)
    safe_name = re.sub(r"[^A-Za-z0-9._\- ()]", "_", os.path.basename(filename))
    dest_path = os.path.join(UPLOADS_DIR, safe_name)
    with open(dest_path, "wb") as f:
        f.write(pdf_bytes)
    return dest_path


def _load_pdf_into_preview(filename: str, pdf_bytes: bytes) -> None:
    """Extracts PDF marksheet data and stages it for preview and confirmation."""
    _save_uploaded_pdf(filename, pdf_bytes)
    extraction = extract_marksheet(pdf_bytes, filename=filename)
    processed = process_and_validate(extraction)

    st.session_state["pending_extraction"] = extraction
    st.session_state["pending_processed"] = processed
    st.session_state["preview_source_id"] = f"{filename}:{len(pdf_bytes)}"


def init_session_state() -> None:
    """Initializes session state keys cleanly."""
    defaults: Dict[str, Any] = {
        "nav_page": "Upload & Preview PDF",
        "pending_extraction": None,
        "pending_processed": None,
        "preview_source_id": None,
        "verified_df": pd.DataFrame(),
        "verified_meta": {},
        "verified_validation": None,
        "selected_student_roll": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def render_upload_preview_page() -> None:
    """Step 1: PDF Upload, Extraction Preview, Validation Warnings, and Confirmation."""
    render_page_header(
        "PDF Marksheet Upload & Verification",
        "Upload a college marksheet PDF, inspect extracted records and validation checks, then confirm to load analytics.",
    )

    if os.path.exists(REFERENCE_PDF_PATH):
        col_up, col_ref = st.columns([2.2, 1.0])
        with col_up:
            uploaded_file = st.file_uploader(
                "Upload Marksheet PDF",
                type=["pdf"],
                help="Primary input: College internal assessment marksheet in PDF format (CSV files are not accepted).",
            )
        with col_ref:
            st.markdown("<div style='height: 26px;'></div>", unsafe_allow_html=True)
            if st.button("Load Reference PDF (S1 F)", use_container_width=True):
                with open(REFERENCE_PDF_PATH, "rb") as f:
                    _load_pdf_into_preview("S1 F FIRST SERIES MARKS.pdf", f.read())
                st.rerun()
    else:
        uploaded_file = st.file_uploader(
            "Upload Marksheet PDF",
            type=["pdf"],
            help="Primary input: College internal assessment marksheet in PDF format (CSV files are not accepted).",
        )

    if uploaded_file is not None:
        pdf_bytes = uploaded_file.getvalue()
        source_id = f"{uploaded_file.name}:{len(pdf_bytes)}"
        if st.session_state["preview_source_id"] != source_id:
            with st.spinner("Extracting marksheet tables using PyMuPDF and pdfplumber..."):
                _load_pdf_into_preview(uploaded_file.name, pdf_bytes)

    extraction = st.session_state["pending_extraction"]
    processed = st.session_state["pending_processed"]

    if not extraction or not processed:
        st.markdown(
            """
            <div class="mn-card-grey">
                <strong>Ready for PDF Input</strong><br/>
                <span style="color:#4B5563; font-size:0.9rem;">
                    Select a marksheet PDF above to extract student records from the main marks tables,
                    validate totals, percentages, AB (absent), and blank cells, and confirm before analysis.
                </span>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    meta = extraction["metadata"]
    validation = processed["validation"]
    preview_df = processed["preview_df"]

    # 1 & 2. Display uploaded filename & number of pages + record count
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        render_kpi_card("Uploaded Filename", extraction["filename"], "PDF Marksheet")
    with m2:
        pages_scanned = ", ".join(str(p) for p in extraction["pages_scanned"]) or "None"
        render_kpi_card("Number of Pages", str(extraction["page_count"]), f"Main tables: Pages {pages_scanned}")
    with m3:
        render_kpi_card("Extracted Records", str(validation["total_records"]), "6 separate assessments (A1–A6)")
    with m4:
        status_text = "Clean" if validation["is_clean"] else f"{len(validation['errors'])} Error(s)"
        sub_text = (
            f"AB: {len(validation['absent_details'])} | Blank: {len(validation['blank_details'])}"
        )
        render_kpi_card("Validation Status", status_text, sub_text)

    st.markdown(
        f"""
        <div class="mn-card-grey" style="padding: 12px 16px;">
            <strong>{html.escape(meta.get('college', ''))}</strong> &bull;
            {html.escape(meta.get('branch', ''))} &bull;
            {html.escape(meta.get('semester', ''))} ({html.escape(meta.get('academic_year', ''))})
        </div>
        """,
        unsafe_allow_html=True,
    )

    # 5. Show validation errors & warnings BEFORE accepting the dataset
    if validation["errors"]:
        st.error(
            f"Extraction / Validation Errors Detected ({len(validation['errors'])}). "
            "Review carefully before confirming — incorrect values are preserved, not silently altered."
        )
        with st.expander("View Extraction Errors", expanded=True):
            for err in validation["errors"]:
                st.write(f"- {err}")

    if validation["warnings"]:
        st.warning(
            f"Validation Notices ({len(validation['warnings'])}): "
            f"{len(validation['absent_details'])} student(s) with AB (Absent) and "
            f"{len(validation['blank_details'])} student(s) with Blank/empty cells."
        )
        with st.expander("View Absent (AB) & Blank Cell Notices", expanded=False):
            for warn in validation["warnings"]:
                st.write(f"- {warn}")
    elif validation["is_clean"]:
        st.success("All extracted records, totals (/200), percentages, and roll numbers passed validation.")

    # 4. Editable-looking preview (source PDF is never modified automatically)
    st.subheader("Extracted Student Marks Preview")
    st.caption(
        "Inspect the extracted records below. A5 and A6 (GXEST104) are kept as separate columns. "
        "AB indicates Absent and empty cells indicate Blank entries."
    )

    edited_df = st.data_editor(
        preview_df,
        use_container_width=True,
        hide_index=True,
        height=420,
        key=f"preview_editor_{st.session_state['preview_source_id']}",
        column_config={
            "Roll Number": st.column_config.TextColumn("Roll Number", width="small"),
            "Student Name": st.column_config.TextColumn("Student Name", width="medium"),
            "A1": st.column_config.TextColumn("A1 (/40)", width="small"),
            "A2": st.column_config.TextColumn("A2 (/40)", width="small"),
            "A3": st.column_config.TextColumn("A3 (/40)", width="small"),
            "A4": st.column_config.TextColumn("A4 (/40)", width="small"),
            "A5": st.column_config.TextColumn("A5 (/20)", width="small"),
            "A6": st.column_config.TextColumn("A6 (/20)", width="small"),
            "Total Marks": st.column_config.TextColumn("Total (/200)", width="small"),
            "Percentage": st.column_config.TextColumn("Percentage (%)", width="small"),
            "Validation Status": st.column_config.TextColumn("Validation Status", disabled=True),
        },
    )

    # 6. Re-validate & Confirmation Controls
    btn_col1, btn_col2, _ = st.columns([1.4, 1.8, 2.0])
    with btn_col1:
        if st.button("Re-validate Preview Table", use_container_width=True):
            revalidated = revalidate_edited_preview(edited_df, extraction)
            st.session_state["pending_processed"] = revalidated
            st.rerun()

    with btn_col2:
        allow_confirm = True
        if not validation["is_clean"]:
            allow_confirm = st.checkbox(
                "Acknowledge validation errors and proceed anyway",
                key="ack_validation_errors",
            )
        if st.button(
            "Confirm & Load Dataset into Markly",
            type="primary",
            use_container_width=True,
            disabled=not allow_confirm or preview_df.empty,
        ):
            final_processed = revalidate_edited_preview(edited_df, extraction)
            verified_df = build_verified_dataframe(final_processed["parsed_rows"])
            st.session_state["verified_df"] = verified_df
            st.session_state["verified_meta"] = {
                **meta,
                "filename": extraction["filename"],
                "page_count": extraction["page_count"],
                "pages_scanned": extraction["pages_scanned"],
            }
            st.session_state["verified_validation"] = final_processed["validation"]
            st.session_state["selected_student_roll"] = None
            st.session_state["nav_page"] = "Dashboard"
            st.rerun()


def _require_verified_dataset() -> bool:
    """Shows a clear prompt if the user has not yet confirmed an uploaded PDF."""
    if st.session_state["verified_df"].empty:
        st.info(
            "No verified dataset loaded yet. Please upload a marksheet PDF, inspect the preview, "
            "and click **Confirm & Load Dataset into Markly**."
        )
        if st.button("Go to Upload & Preview PDF", type="primary"):
            st.session_state["nav_page"] = "Upload & Preview PDF"
            st.rerun()
        return False
    return True


def render_dashboard_page() -> None:
    """Section 5: Confirmed Class Analytics Dashboard."""
    render_page_header(
        "Academic Analytics Dashboard",
        "Verified cohort overview, overall topper(s), subject averages, and separate assessment averages.",
    )
    if not _require_verified_dataset():
        return

    df = st.session_state["verified_df"]
    summary = get_dashboard_summary(df)
    subject_analyses = get_subject_analyses(df)
    assessment_df = get_assessment_averages(df)

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("Total Students", str(summary["total_students"]), "Verified cohort records")
    with k2:
        render_kpi_card("Number of Subjects", str(summary["num_subjects"]), f"{summary['num_assessments']} assessments (A1–A6)")
    with k3:
        render_kpi_card(
            "Class Average",
            f"{summary['class_avg_pct']}%",
            f"{summary['class_avg_marks']} / 200 marks",
        )
    with k4:
        topper_count = len(summary["toppers"])
        top_score = f"{summary['highest_total']}/200 ({summary['highest_pct']}%)"
        render_kpi_card("Highest Score", top_score, f"{topper_count} overall topper(s)")

    # Overall Class Topper (including ties)
    st.subheader("Overall Class Topper(s)")
    if summary["toppers"]:
        t_cols = st.columns(len(summary["toppers"]))
        for idx, t in enumerate(summary["toppers"]):
            with t_cols[idx]:
                st.markdown(
                    f"""
                    <div class="mn-card-green">
                        <span class="mn-badge">Overall Class Topper</span>
                        <h3 style="margin: 8px 0 4px 0; color:#111827;">{html.escape(t['name'])}</h3>
                        <div class="mn-mono">{html.escape(t['roll_no'])}</div>
                        <div style="margin-top: 10px; font-size: 1.15rem; font-weight: 700; color:#1B4332;">
                            {t['total_marks']} / 200 &nbsp;&bull;&nbsp; {t['percentage']}%
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    # Subject-wise Average & Assessment-wise Average
    chart_c1, chart_c2 = st.columns(2, gap="large")
    with chart_c1:
        st.subheader("Subject-Wise Average")
        fig_sub = plot_subject_averages(subject_analyses)
        st.pyplot(fig_sub, use_container_width=True)
        plt.close(fig_sub)

        sub_table_df = pd.DataFrame(
            [
                {
                    "Subject Code": s["code"],
                    "Subject Name": s["name"],
                    "Average Marks (/40)": s["average_marks"],
                    "Average (%)": s["average_pct"],
                }
                for s in subject_analyses
            ]
        )
        st.dataframe(sub_table_df, use_container_width=True, hide_index=True)

    with chart_c2:
        st.subheader("Assessment-Wise Average (A1–A6)")
        fig_ass = plot_assessment_averages(assessment_df)
        st.pyplot(fig_ass, use_container_width=True)
        plt.close(fig_ass)

        st.dataframe(
            assessment_df[["Assessment", "Subject", "Max Marks", "Average Marks", "Average (%)"]],
            use_container_width=True,
            hide_index=True,
        )


def render_student_analysis_page() -> None:
    """Section 6: Student Search & Individual Student Profile (Rank ONLY inside selected profile)."""
    render_page_header(
        "Student Analysis",
        "Search by roll number or student name to inspect individual assessment and subject performance.",
    )
    if not _require_verified_dataset():
        return

    df = st.session_state["verified_df"]
    meta = st.session_state["verified_meta"]

    s_col1, s_col2 = st.columns([2.2, 1.0])
    with s_col1:
        query = st.text_input(
            "Search Student",
            placeholder="Search by Roll Number (e.g. EE26F17) or Name (e.g. DEVAMRITHA)...",
        )
    matches = search_students(df, query)
    with s_col2:
        st.markdown("<div style='height: 28px;'></div>", unsafe_allow_html=True)
        st.caption(f"Showing {len(matches)} of {len(df)} students (sorted by Roll Number)")

    if matches.empty:
        st.warning("No matching student found for that search query.")
        return

    # Selector contains ONLY Roll Number and Name (never rank!)
    options = [f"{r['roll_no']} — {r['name']}" for _, r in matches.iterrows()]
    default_idx = 0
    if st.session_state["selected_student_roll"]:
        for i, opt in enumerate(options):
            if opt.startswith(st.session_state["selected_student_roll"] + " — "):
                default_idx = i
                break

    selected_opt = st.selectbox("Select Student Profile", options, index=default_idx)
    selected_roll = selected_opt.split(" — ")[0]
    st.session_state["selected_student_roll"] = selected_roll

    profile = get_student_analysis(df, selected_roll)
    if not profile:
        st.error("Could not load selected student profile.")
        return

    # Selected Student Banner (Rank appears ONLY here!)
    st.markdown(
        f"""
        <div class="mn-card-green">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;">
                <div>
                    <div class="mn-mono" style="font-size:0.95rem;">{html.escape(profile['roll_no'])}</div>
                    <h2 style="margin:4px 0 4px 0; color:#111827;">{html.escape(profile['name'])}</h2>
                    <div style="font-size:0.86rem; color:#4B5563;">
                        {html.escape(meta.get('college', ''))} &bull; {html.escape(meta.get('semester', ''))}
                    </div>
                </div>
                <div style="text-align:right; background:#FFFFFF; border:1px solid #B7E4C7; border-radius:10px; padding:10px 18px;">
                    <div class="mn-kpi-label" style="margin-bottom:2px;">Individual Class Rank</div>
                    <div style="font-size:1.7rem; font-weight:700; color:#1B4332;">#{profile['rank']}</div>
                    <div style="font-size:0.78rem; color:#6B7280;">of {profile['total_students']} students</div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    k1, k2, k3 = st.columns(3)
    with k1:
        render_kpi_card("Total Marks", f"{profile['total_marks']} / {profile['max_total']}", "Overall Score")
    with k2:
        render_kpi_card("Percentage", f"{profile['percentage']}%", f"Class Average: {profile['class_avg_pct']}%")
    with k3:
        diff = round(profile["percentage"] - profile["class_avg_pct"], 2)
        sign = "+" if diff >= 0 else ""
        render_kpi_card("Vs Class Average", f"{sign}{diff}%", "Percentage points")

    left_col, right_col = st.columns([1.05, 0.95], gap="large")
    with left_col:
        st.subheader("Assessment-Wise Marks (A1–A6)")
        ass_table = pd.DataFrame(
            [
                {
                    "Assessment": a["code"],
                    "Subject": a["subject_code"],
                    "Marks": a["raw_value"],
                    "Max": a["max_marks"],
                    "Class Avg": a["class_avg"],
                    "Status": a["status"],
                }
                for a in profile["assessments"]
            ]
        )
        st.dataframe(ass_table, use_container_width=True, hide_index=True)

    with right_col:
        st.subheader("Subject-Wise Performance")
        fig_stu = plot_student_vs_class(profile)
        st.pyplot(fig_stu, use_container_width=True)
        plt.close(fig_stu)

    st.subheader("Subject Breakdown")
    sub_table = pd.DataFrame(
        [
            {
                "Code": s["code"],
                "Subject Name": s["name"],
                "Assessments": s["assessments"],
                "Marks": s["display_mark"],
                "Max": s["max_marks"],
                "Percentage (%)": s["percentage"] if s["status"] == "PRESENT" else s["status"],
                "Class Avg": s["class_avg"],
            }
            for s in profile["subjects"]
        ]
    )
    st.dataframe(sub_table, use_container_width=True, hide_index=True)

    student_pdf = generate_student_report_pdf(profile, meta)
    st.download_button(
        label=f"Download Individual PDF Report ({profile['roll_no']})",
        data=student_pdf,
        file_name=f"Markly_{profile['roll_no']}.pdf",
        mime="application/pdf",
    )


def render_subject_analysis_page() -> None:
    """Section 7: Subject & Assessment Analysis (no leaderboards, Top-N, grade distributions, or fail reports)."""
    render_page_header(
        "Subject & Assessment Analysis",
        "Subject averages, separate assessment averages (A1–A6), highest marks, and tie-aware subject toppers.",
    )
    if not _require_verified_dataset():
        return

    df = st.session_state["verified_df"]
    subject_analyses = get_subject_analyses(df)
    assessment_df = get_assessment_averages(df)

    c1, c2 = st.columns(2, gap="large")
    with c1:
        fig1 = plot_subject_avg_vs_highest(subject_analyses)
        st.pyplot(fig1, use_container_width=True)
        plt.close(fig1)
    with c2:
        fig2 = plot_assessment_averages(assessment_df)
        st.pyplot(fig2, use_container_width=True)
        plt.close(fig2)

    st.subheader("Assessment-Wise Averages (A1–A6 Separate)")
    st.dataframe(assessment_df, use_container_width=True, hide_index=True)

    st.subheader("Subject-Wise Averages, Highest Marks & Subject Toppers")
    for sub in subject_analyses:
        toppers_html = ", ".join(
            f"<strong>{html.escape(t['name'])}</strong> (<span class='mn-mono'>{html.escape(t['roll_no'])}</span> — {t['marks']}/{int(sub['max_marks'])})"
            for t in sub["toppers"]
        )
        assessments_label = " + ".join(sub["assessments"])
        st.markdown(
            f"""
            <div class="mn-card-grey">
                <div style="display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap; gap:12px;">
                    <div>
                        <span class="mn-badge">{html.escape(sub['code'])} &bull; {html.escape(assessments_label)}</span>
                        <h4 style="margin:8px 0 4px 0; color:#111827;">{html.escape(sub['name'])}</h4>
                        <div style="font-size:0.88rem; color:#4B5563;">
                            Subject Topper(s): {toppers_html}
                        </div>
                    </div>
                    <div style="display:flex; gap:18px; flex-wrap:wrap;">
                        <div>
                            <div class="mn-kpi-label">Subject Average</div>
                            <div style="font-size:1.25rem; font-weight:700; color:#1B4332;">
                                {sub['average_marks']}/{int(sub['max_marks'])} ({sub['average_pct']}%)
                            </div>
                        </div>
                        <div>
                            <div class="mn-kpi-label">Highest Mark</div>
                            <div style="font-size:1.25rem; font-weight:700; color:#111827;">
                                {sub['highest_marks']}/{int(sub['max_marks'])}
                            </div>
                        </div>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_reports_page() -> None:
    """ReportLab PDF export page."""
    render_page_header(
        "Academic PDF Reports",
        "Generate and download structured ReportLab PDF reports for the verified dataset.",
    )
    if not _require_verified_dataset():
        return

    df = st.session_state["verified_df"]
    meta = st.session_state["verified_meta"]
    summary = get_dashboard_summary(df)
    subject_analyses = get_subject_analyses(df)
    assessment_df = get_assessment_averages(df)

    col1, col2 = st.columns(2, gap="large")
    with col1:
        st.markdown(
            """
            <div class="mn-card-grey">
                <h4 style="margin-top:0;">Class Analytics Report (PDF)</h4>
                <p style="font-size:0.9rem; color:#4B5563;">
                    Includes class summary KPIs, overall topper(s), subject averages and toppers,
                    separate A1–A6 assessment averages, and a roll-sorted student marks table.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        class_pdf_path = os.path.join(REPORTS_DIR, "Markly_Class_Report.pdf")
        class_pdf_bytes = generate_class_report_pdf(
            df, meta, summary, subject_analyses, assessment_df, save_path=class_pdf_path
        )
        st.download_button(
            "Download Class Report (PDF)",
            data=class_pdf_bytes,
            file_name="Markly_Class_Report.pdf",
            mime="application/pdf",
            type="primary",
            use_container_width=True,
        )

    with col2:
        st.markdown(
            """
            <div class="mn-card-grey">
                <h4 style="margin-top:0;">Individual Student Report (PDF)</h4>
                <p style="font-size:0.9rem; color:#4B5563;">
                    Select any student to download their individual performance summary,
                    including individual rank, A1–A6 assessments, and subject breakdown.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        sorted_students = search_students(df)
        opts = [f"{r['roll_no']} — {r['name']}" for _, r in sorted_students.iterrows()]
        chosen = st.selectbox("Choose Student", opts, key="report_student_select")
        if chosen:
            roll = chosen.split(" — ")[0]
            profile = get_student_analysis(df, roll)
            if profile:
                ind_pdf_path = os.path.join(REPORTS_DIR, f"Report_{roll}.pdf")
                ind_bytes = generate_student_report_pdf(profile, meta, save_path=ind_pdf_path)
                st.download_button(
                    f"Download {roll} Report (PDF)",
                    data=ind_bytes,
                    file_name=f"Markly_{roll}.pdf",
                    mime="application/pdf",
                    use_container_width=True,
                )


def render_brain_behind_page() -> None:
    """Simple team credits page: Brain Behind Markly."""
    render_page_header(
        "The People Behind Markly",
        "Built with curiosity, collaboration and code.",
    )

    team_members = [
        "ADWAITH R",
        "AGNAL SURESH",
        "AMAL KRISHNA",
    ]

    cols = st.columns(3, gap="medium")
    for idx, member in enumerate(team_members):
        with cols[idx]:
            st.markdown(
                f"""
                <div class="mn-card" style="text-align: center; padding: 24px 16px;">
                    <div style="font-size: 1.1rem; font-weight: 700; color: #111827; letter-spacing: 0.02em;">
                        {html.escape(member)}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def main() -> None:
    inject_minimalist_css()
    init_session_state()

    with st.sidebar:
        st.markdown(
            """
            <div style="padding-bottom: 12px; border-bottom: 1px solid #E5E7EB; margin-bottom: 16px;">
                <div style="font-size: 1.35rem; font-weight: 700; color: #1B4332; letter-spacing: -0.02em;">
                    Markly
                </div>
                <div style="font-size: 0.82rem; color: #6B7280; margin-top: 2px;">
                    Academic Analytics, Simplified.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        verified_df = st.session_state["verified_df"]
        verified_meta = st.session_state["verified_meta"]
        if not verified_df.empty:
            st.markdown(
                f"""
                <div class="mn-card-green" style="padding: 10px 12px; margin-bottom: 16px;">
                    <div style="font-size: 0.72rem; text-transform: uppercase; font-weight: 700; color: #1B4332;">
                        Verified Dataset
                    </div>
                    <div style="font-size: 0.84rem; font-weight: 600; color: #111827; margin-top: 2px; word-break: break-word;">
                        {html.escape(verified_meta.get('filename', ''))}
                    </div>
                    <div style="font-size: 0.78rem; color: #2D6A4F; margin-top: 2px;">
                        {len(verified_df)} students &bull; {verified_meta.get('page_count', 0)} pages
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                """
                <div class="mn-card" style="padding: 10px 12px; margin-bottom: 16px;">
                    <div style="font-size: 0.72rem; text-transform: uppercase; font-weight: 700; color: #6B7280;">
                        Dataset Status
                    </div>
                    <div style="font-size: 0.84rem; color: #374151; margin-top: 2px;">
                        Awaiting PDF upload &amp; confirmation
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        nav_options = [
            "Upload & Preview PDF",
            "Dashboard",
            "Student Analysis",
            "Subject Analysis",
            "Reports",
            "Brain Behind Markly",
        ]
        selected_nav = st.radio(
            "Navigation",
            nav_options,
            index=nav_options.index(st.session_state["nav_page"])
            if st.session_state["nav_page"] in nav_options
            else 0,
            label_visibility="collapsed",
        )
        if selected_nav != st.session_state["nav_page"]:
            st.session_state["nav_page"] = selected_nav
            st.rerun()

    page = st.session_state["nav_page"]
    if page == "Upload & Preview PDF":
        render_upload_preview_page()
    elif page == "Dashboard":
        render_dashboard_page()
    elif page == "Student Analysis":
        render_student_analysis_page()
    elif page == "Subject Analysis":
        render_subject_analysis_page()
    elif page == "Reports":
        render_reports_page()
    elif page == "Brain Behind Markly":
        render_brain_behind_page()


if __name__ == "__main__":
    main()
