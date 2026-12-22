"""Evidence-grounded RAG chatbot for auto declaration comparisons.

Uses OpenAI embeddings for retrieval and the Responses API for answer generation.
Only uploaded declaration text and validated comparison facts are supplied as context.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np

EMBEDDING_MODEL = "text-embedding-3-small"
DEFAULT_CHAT_MODEL = "gpt-4.1-mini"


def _insurer(doc: dict[str, Any]) -> str:
    return (doc.get("insurer") or {}).get("value") or doc.get("filename", "Unknown document")


def build_rag_chunks(documents: list[dict], insights: list[str] | None = None) -> list[dict]:
    """Create page-level and structured evidence chunks with source metadata."""
    chunks: list[dict] = []
    for doc in documents:
        name = _insurer(doc)
        pages = doc.get("pages") or []
        if pages:
            for page in pages:
                page_no = page.get("page", "?")
                text = (page.get("text") or "").strip()
                if text:
                    chunks.append({
                        "text": f"Insurer/document: {name}\nSource page: {page_no}\nDeclaration text:\n{text}",
                        "source": name,
                        "page": page_no,
                        "kind": "declaration page",
                    })
        # Add extracted structured fields and exact field evidence, grouped by source page.
        by_page: dict[Any, list[str]] = {}
        for key in ["insurer", "policy_number", "named_insured", "policy_term", "vehicle", "risk_state", "total_premium"]:
            field = doc.get(key) or {}
            if field.get("value") is not None:
                pg = field.get("page") or "unknown"
                by_page.setdefault(pg, []).append(
                    f"{key}: {field.get('value')} (evidence: {field.get('evidence') or 'not available'})"
                )
        for cov in doc.get("coverages", []):
            pg = cov.get("page") or "unknown"
            by_page.setdefault(pg, []).append(
                "Coverage: {name}; normalized: {canonical}; limit: {limit}; deductible: {ded}; "
                "base premium: ${premium:.2f}; evidence: {evidence}".format(
                    name=cov.get("source_name"), canonical=cov.get("canonical_name"),
                    limit=cov.get("limit"), ded=cov.get("deductible") or "MISSING",
                    premium=float(cov.get("base_premium") or 0), evidence=cov.get("evidence") or "not available"
                )
            )
        for adj in doc.get("adjustments", []):
            pg = adj.get("page") or "unknown"
            by_page.setdefault(pg, []).append(
                f"{adj.get('type')}: {adj.get('name')} = ${float(adj.get('amount') or 0):.2f}; evidence: {adj.get('evidence') or 'not available'}"
            )
        for pg, lines in by_page.items():
            chunks.append({
                "text": f"Insurer/document: {name}\nExtracted structured fields, source page {pg}:\n" + "\n".join(lines),
                "source": name,
                "page": pg,
                "kind": "extracted fields",
            })
    for idx, insight in enumerate(insights or [], start=1):
        chunks.append({
            "text": f"Validated comparison observation {idx}: {insight}",
            "source": "Comparison analysis",
            "page": "—",
            "kind": "validated observation",
        })
    return chunks


def embed_texts(client: OpenAI, texts: list[str]) -> np.ndarray:
    response = client.embeddings.create(model=EMBEDDING_MODEL, input=texts)
    return np.asarray([item.embedding for item in response.data], dtype=np.float32)


def create_rag_index(client: OpenAI, chunks: list[dict]) -> dict:
    if not chunks:
        return {"chunks": [], "vectors": np.empty((0, 0), dtype=np.float32)}
    vectors = embed_texts(client, [chunk["text"] for chunk in chunks])
    return {"chunks": chunks, "vectors": vectors}


def retrieve_context(client: OpenAI, question: str, index: dict, top_k: int = 6) -> list[dict]:
    chunks = index.get("chunks", [])
    vectors = index.get("vectors")
    if not chunks or vectors is None or len(vectors) == 0:
        return []
    query_vector = embed_texts(client, [question])[0]
    denom = (np.linalg.norm(vectors, axis=1) * np.linalg.norm(query_vector))
    scores = np.divide(vectors @ query_vector, denom, out=np.zeros(len(vectors)), where=denom != 0)
    selected = np.argsort(scores)[::-1][: min(top_k, len(chunks))]
    results = []
    for i in selected:
        item = dict(chunks[int(i)])
        item["score"] = float(scores[int(i)])
        results.append(item)
    return results


def answer_question(
    client: OpenAI,
    question: str,
    index: dict,
    history: list[dict] | None = None,
    model: str = DEFAULT_CHAT_MODEL,
) -> tuple[str, list[dict]]:
    retrieved = retrieve_context(client, question, index)
    if not retrieved:
        return "I couldn't find relevant evidence in the uploaded declarations. Please upload and process the documents first.", []

    context_blocks = []
    for n, item in enumerate(retrieved, start=1):
        citation = f"[{item['source']} | Page {item['page']}]"
        context_blocks.append(f"SOURCE {n} {citation}\n{item['text']}")
    context = "\n\n---\n\n".join(context_blocks)

    prior = []
    for turn in (history or [])[-6:]:
        role = "Analyst" if turn.get("role") == "user" else "Assistant"
        prior.append(f"{role}: {turn.get('content', '')}")
    history_text = "\n".join(prior) if prior else "No previous conversation."

    instructions = (
        "You are an insurance competitive-analysis assistant. Answer only from the retrieved context. "
        "Do not invent policy terms, prices, deductibles, underwriting rules, exclusions, product availability, "
        "or causal explanations. Distinguish document facts from hypotheses. If evidence is insufficient, say so "
        "and identify what a human analyst should verify. For numerical comparisons, use only values shown in context; "
        "do not recompute or override the application's premium reconciliation. Cite every material factual claim "
        "using the exact source labels supplied, e.g. [Colton Creek | Page 1]. If a comparison observation has no "
        "document page, cite [Comparison analysis]. Explain that declaration pages describe selected policy terms, "
        "not the insurer's complete product catalog or all underwriting rules. Keep answers concise and useful."
    )
    prompt = (
        f"RETRIEVED EVIDENCE:\n{context}\n\n"
        f"RECENT CHAT:\n{history_text}\n\n"
        f"ANALYST QUESTION:\n{question}\n\n"
        "Answer with a clear explanation and source citations."
    )
    response = client.responses.create(model=model, instructions=instructions, input=prompt)
    return response.output_text.strip(), retrieved
