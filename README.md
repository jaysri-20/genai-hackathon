# Competitive Analysis AI Assistant

A Streamlit prototype for extracting and comparing synthetic/authorized auto insurance declaration PDFs.

## Features
- Multi-PDF upload and page-by-page text extraction
- Optional OCR fallback (requires local Tesseract installation)
- Structured policy, vehicle, coverage and adjustment extraction
- Coverage synonym normalization
- Premium reconciliation: base premiums + discounts + surcharges + endorsements + fees
- Missing deductible and inconsistent total flags
- Evidence snippets and source page display
- Excel and PDF exports
- Reviewer correction for missing deductible values

## Setup (VS Code terminal)
```bash
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# macOS/Linux
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```
Open the local URL printed by Streamlit, usually http://localhost:8501.

## OCR setup (optional)
Install Tesseract OCR separately and ensure the `tesseract` executable is on PATH. Then tick “Enable OCR fallback” in the app.

## Important
The included extractor is a transparent regex baseline designed for the included synthetic format. Real declarations have different layouts; add insurer/layout-specific parsers or a carefully governed document-AI/LLM extraction stage. Always retain evidence and route uncertain values to human review. Do not upload real personal data to unapproved services.
