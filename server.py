from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from modules.pdf_extractor import extract_pdf_pages
from modules.field_extractor import extract_declaration
from modules.coverage_normalizer import normalize_document
from modules.premium_calculator import reconcile
from modules.comparison import build_coverage_comparison, build_premium_comparison
from modules.insights import generate_insights
from modules.report_generator import excel_bytes, pdf_bytes
from modules.rag_chatbot import build_rag_chunks, create_rag_index, answer_question

ROOT = Path(__file__).resolve().parent
app = FastAPI(title="Competitive Analysis AI Assistant", version="2.0.0")
app.mount("/static", StaticFiles(directory=ROOT / "web"), name="static")

# Hackathon prototype state. Use a database/object store and per-user sessions for production.
STATE: dict[str, Any] = {"documents": [], "rag_index": None, "history": [], "uploads": []}


class ChatRequest(BaseModel):
    question: str


class CorrectionRequest(BaseModel):
    document_index: int
    coverage_index: int
    deductible: str


def insurer_name(doc: dict) -> str:
    return (doc.get("insurer") or {}).get("value") or doc.get("filename", "Unknown")


def current_data() -> dict:
    docs = STATE["documents"]
    premium = build_premium_comparison(docs) if docs else pd.DataFrame()
    coverage = build_coverage_comparison(docs) if docs else pd.DataFrame()
    insights = generate_insights(docs) if docs else []
    reconciliations = [reconcile(d) for d in docs]
    totals = [r["stated_total"] for r in reconciliations if r["stated_total"] is not None]
    spread = round(max(totals) - min(totals), 2) if totals else None
    average = round(sum(totals) / len(totals), 2) if totals else None
    exceptions = []
    for di, doc in enumerate(docs):
        rec = reconciliations[di]
        for ci, cov in enumerate(doc.get("coverages", [])):
            if not cov.get("deductible"):
                exceptions.append({"document": insurer_name(doc), "issue": "Missing deductible", "detail": cov.get("source_name"), "page": cov.get("page"), "document_index": di, "coverage_index": ci, "type": "deductible"})
        if not rec["is_reconciled"]:
            exceptions.append({"document": insurer_name(doc), "issue": "Premium total mismatch or missing", "detail": f"Calculated ${rec['calculated_total']:,.2f}; displayed {rec['stated_total']}", "page": (doc.get("total_premium") or {}).get("page"), "document_index": di, "coverage_index": None, "type": "premium"})
        if len(doc.get("coverages", [])) != 6:
            exceptions.append({"document": insurer_name(doc), "issue": "Coverage count mismatch", "detail": f"Expected 6; extracted {len(doc.get('coverages', []))}", "page": "—", "document_index": di, "coverage_index": None, "type": "coverage_count"})
        names = [a.get("name", "").strip().lower() for a in doc.get("adjustments", []) if a.get("type") == "Endorsement"]
        for label in sorted({n for n in names if names.count(n) > 1}):
            exceptions.append({"document": insurer_name(doc), "issue": "Possible duplicate endorsement", "detail": label, "page": "—", "document_index": di, "coverage_index": None, "type": "duplicate"})
    return {"documents": docs, "premium": premium.to_dict(orient="records"), "coverage": coverage.to_dict(orient="records"), "insights": insights, "reconciliations": reconciliations, "exceptions": exceptions, "metrics": {"insurers": len(docs), "coverage_count": min((len(d.get("coverages", [])) for d in docs), default=0), "average_premium": average, "premium_spread": spread, "reconciled": sum(1 for r in reconciliations if r["is_reconciled"]), "exception_count": len(exceptions)}, "rag_ready": STATE["rag_index"] is not None}


@app.get("/")
def home():
    return FileResponse(ROOT / "web" / "index.html")


@app.get("/api/status")
def status():
    return {"ready": bool(STATE["documents"]), "document_count": len(STATE["documents"]), "rag_ready": STATE["rag_index"] is not None, "chat_model": os.getenv("OPENAI_CHAT_MODEL", "gpt-4.1-mini")}


@app.get("/api/data")
def get_data():
    return current_data()


@app.post("/api/upload")
async def upload(files: list[UploadFile] = File(...), use_ocr: bool = False):
    if not files:
        raise HTTPException(400, "Upload at least one PDF.")
    parsed_docs = []
    upload_names = []
    for file in files:
        if not file.filename.lower().endswith(".pdf"):
            raise HTTPException(400, f"{file.filename} is not a PDF.")
        content = await file.read()
        try:
            pages = extract_pdf_pages(content, use_ocr=use_ocr)
            parsed = normalize_document(extract_declaration(pages, file.filename))
            parsed_docs.append(parsed)
            upload_names.append(file.filename)
        except Exception as exc:
            raise HTTPException(422, f"Could not process {file.filename}: {exc}") from exc
    STATE.update(documents=parsed_docs, rag_index=None, history=[], uploads=upload_names)
    return {"message": f"Processed {len(parsed_docs)} PDF(s).", "data": current_data()}


@app.post("/api/index")
def build_index():
    if not STATE["documents"]:
        raise HTTPException(400, "Upload and process PDFs first.")
    key = os.getenv("OPENAI_API_KEY")
    if not key:
        raise HTTPException(400, "OPENAI_API_KEY is not configured. Set it in your terminal and restart the server.")
    try:
        from openai import OpenAI
        client = OpenAI(api_key=key)
        chunks = build_rag_chunks(STATE["documents"], generate_insights(STATE["documents"]))
        STATE["rag_index"] = create_rag_index(client, chunks)
        STATE["history"] = []
        return {"ready": True, "chunk_count": len(chunks), "model": os.getenv("OPENAI_CHAT_MODEL", "gpt-4.1-mini")}
    except Exception as exc:
        raise HTTPException(502, f"Could not build the RAG index: {exc}") from exc


@app.post("/api/chat")
def chat(request: ChatRequest):
    if STATE["rag_index"] is None:
        raise HTTPException(400, "Build the knowledge index before asking questions.")
    if not os.getenv("OPENAI_API_KEY"):
        raise HTTPException(400, "OPENAI_API_KEY is not configured.")
    try:
        from openai import OpenAI
        client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
        answer, sources = answer_question(client, request.question, STATE["rag_index"], STATE["history"], os.getenv("OPENAI_CHAT_MODEL", "gpt-4.1-mini"))
        STATE["history"].extend([{"role": "user", "content": request.question}, {"role": "assistant", "content": answer}])
        return {"answer": answer, "sources": sources}
    except Exception as exc:
        raise HTTPException(502, f"AI assistant error: {exc}") from exc


@app.post("/api/correction")
def correction(request: CorrectionRequest):
    docs = STATE["documents"]
    if request.document_index < 0 or request.document_index >= len(docs):
        raise HTTPException(404, "Document not found.")
    covs = docs[request.document_index].get("coverages", [])
    if request.coverage_index < 0 or request.coverage_index >= len(covs):
        raise HTTPException(404, "Coverage row not found.")
    if not request.deductible.strip():
        raise HTTPException(400, "Enter a reviewer-confirmed deductible.")
    cov = covs[request.coverage_index]
    cov["original_extracted_value"] = cov.get("deductible")
    cov["deductible"] = request.deductible.strip()
    cov["reviewer_corrected"] = True
    STATE["rag_index"] = None  # rebuild so corrected evidence is reflected in RAG
    return {"message": "Correction saved for this server session. Original extracted value retained.", "data": current_data()}


@app.get("/api/export.xlsx")
def export_excel():
    data = current_data()
    if not data["documents"]:
        raise HTTPException(400, "No processed documents to export.")
    premium = pd.DataFrame(data["premium"])
    coverage = pd.DataFrame(data["coverage"])
    return Response(excel_bytes(coverage, premium), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": "attachment; filename=competitive_analysis_comparison.xlsx"})


@app.get("/api/export.pdf")
def export_pdf():
    data = current_data()
    if not data["documents"]:
        raise HTTPException(400, "No processed documents to export.")
    return Response(pdf_bytes(pd.DataFrame(data["coverage"]), pd.DataFrame(data["premium"]), data["insights"]), media_type="application/pdf", headers={"Content-Disposition": "attachment; filename=competitive_analysis_report.pdf"})
