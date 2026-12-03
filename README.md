# Markly

> *Academic Analytics, Simplified.*

**Markly** is a simple, Python-first Streamlit application for extracting, validating, and analyzing college marksheet PDFs.

---

## Core Features

- **PDF Marksheet Upload**: Upload college internal assessment marksheet PDFs directly.
- **PDF Extraction & Validation**: Uses **PyMuPDF** and **pdfplumber** to extract student records from the main marks tables while skipping summary and chart pages.
- **Preview Before Confirmation**: Inspect extracted records, `AB` (Absent) entries, blank cells, and validation checks before loading data for analysis.
- **Separate Assessments**: Keeps `A1`, `A2`, `A3`, `A4`, `A5`, and `A6` as 6 separate columns (`A5` and `A6` belong to `GXEST104` and are never combined into one assessment column).
- **Dashboard**: Shows total students, number of subjects, class average, overall class topper(s) including ties, subject-wise averages, and assessment-wise averages.
- **Student Analysis**: Search by roll number or name; individual class rank appears only inside the selected student's profile.
- **Subject Analysis**: Shows subject averages, assessment averages, highest marks, and subject toppers including ties (no Top-N lists, ranking leaderboards, grade distributions, or fail reports).
- **PDF Reports**: Export downloadable class and individual student PDF reports via **ReportLab**.
- **Brain Behind Markly**: Credits page featuring the team behind Markly.

---

## Project Structure

```text
MARKLY/
├── app.py
├── requirements.txt
├── README.md
├── modules/
│   ├── __init__.py
│   ├── pdf_reader.py
│   ├── data_processor.py
│   ├── analysis.py
│   └── reports.py
├── assets/
├── uploads/
└── reports/
```

---

## Running Locally

```bash
cd MARKLY
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

---

## Deploying on Streamlit Community Cloud

1. Push the repository to GitHub (uploaded PDFs, generated reports, virtual environments, and cache folders are excluded via `.gitignore`).
2. In Streamlit Community Cloud, create a new app pointing to your repository:
   - **Main file path**: `MARKLY/app.py` (or `app.py` if deploying `MARKLY/` as its own repository root).
   - **Python version**: `3.11` or `3.12` (all dependencies are listed in `requirements.txt`).
