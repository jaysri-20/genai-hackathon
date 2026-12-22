from modules.rag_chatbot import build_rag_chunks


def test_rag_chunks_keep_document_page_provenance():
    docs = [{
        "filename": "colton.pdf",
        "insurer": {"value": "Colton Creek", "page": 1, "evidence": "Insurer: Colton Creek"},
        "total_premium": {"value": 697, "page": 1, "evidence": "Final Total: $697"},
        "pages": [{"page": 1, "text": "Insurer: Colton Creek\\nFinal Total: $697"}],
        "coverages": [{
            "source_name": "Other Than Collision", "canonical_name": "Comprehensive",
            "limit": "ACV", "deductible": "$500", "base_premium": 120,
            "page": 1, "evidence": "Coverage: Other Than Collision"
        }],
        "adjustments": []
    }]
    chunks = build_rag_chunks(docs, ["Displayed total is $697."])
    assert any(c["source"] == "Colton Creek" and c["page"] == 1 for c in chunks)
    assert any("Comprehensive" in c["text"] for c in chunks)
    assert any(c["source"] == "Comparison analysis" for c in chunks)
