# Competitive Analysis AI Assistant — Flexible Web UI

This version replaces the Streamlit-only presentation layer with a **FastAPI backend + custom HTML/CSS/JavaScript frontend**. The frontend uses CSS Grid, reusable panels, design tokens and responsive breakpoints, so the layout can be changed without rewriting extraction, reconciliation or RAG logic.

## Features
- Six custom pages: Upload & Extract, Comparison Dashboard, Document Details, Insights & Analysis, Review & Exceptions, Export Report.
- Dark charcoal / yellow / blue visual theme inspired by the supplied dashboard reference.
- Responsive, asymmetric CSS Grid dashboard cards; adjust `web/styles.css` design tokens and grid areas to redesign.
- Interactive Plotly charts.
- Existing PDF extraction, coverage normalization, deterministic premium reconciliation and report modules retained.
- RAG assistant with OpenAI embeddings (`text-embedding-3-small`) and chat model (`gpt-4.1-mini` by default).
- Human-review correction flow for missing deductibles.

## Run in VS Code (Windows PowerShell)
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:OPENAI_API_KEY="your-api-key"  # optional until you use RAG
$env:OPENAI_CHAT_MODEL="gpt-4.1-mini"
uvicorn app:app --reload
```
Open http://127.0.0.1:8000.

If you do not set `OPENAI_API_KEY`, uploads, comparison, review and exports still work; RAG indexing/chat remain disabled until a key is configured. API usage is billed separately from ChatGPT subscriptions. Never hardcode or commit the key.

## Test with sample PDFs
Use the bundled PDFs in `data/sample_declarations/`:
- `colton_creek.pdf`
- `highland_ridge.pdf`
- `river_valley.pdf`
- `river_valley_corrupted.pdf` (exception test)

Upload the first three, then upload the corrupted River Valley file in a separate run to observe the review queue.

## Layout flexibility
- `web/styles.css`: color tokens, spacing, breakpoints, card styles, CSS Grid areas.
- `web/index.html`: app shell and navigation.
- `web/app.js`: page rendering, charts and frontend interactions.
- `server.py`: HTTP API and application orchestration.
- `modules/`: extraction, normalization, reconciliation, insights, RAG and exports.

The dashboard uses a CSS Grid layout. For example, the `dashboard-grid` areas in `web/styles.css` can be rearranged without touching the backend. You can also replace the frontend with React, Vue, Svelte or another framework while retaining the JSON API.

## API endpoints
- `POST /api/upload` — process multiple PDFs.
- `GET /api/data` — current comparison data.
- `POST /api/index` — build the RAG knowledge index.
- `POST /api/chat` — ask an evidence-grounded question.
- `POST /api/correction` — apply a reviewer-confirmed deductible.
- `GET /api/export.xlsx` and `/api/export.pdf` — download reports.

## Prototype limitations and safety
This is a local hackathon prototype. Application data, chat history and vector index are held in process memory and are not isolated by user; do not expose it to the internet or use real customer data. Production requires authentication, per-user/session data isolation, encrypted storage, retention controls, audit persistence, file validation/size limits, background jobs and a persistent vector store. The regex extractor is a baseline designed around the included synthetic layout; other layouts need additional parsers or governed AI extraction. Declaration pages do not prove full product catalogs, exclusions, underwriting rules or rate competitiveness.
