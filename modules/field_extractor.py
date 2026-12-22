"""Transparent, regex-based baseline extraction. Every field retains evidence and page."""
import re


def _find(pattern, text, cast=str, flags=re.I):
    match = re.search(pattern, text, flags)
    if not match:
        return {"value": None, "confidence": 0.0, "evidence": None, "page": None}
    raw = match.group(1).strip()
    try:
        value = cast(raw.replace(",", "").replace("$", ""))
    except Exception:
        value = raw
    return {"value": value, "confidence": 0.96, "evidence": match.group(0), "page": 1}


def extract_declaration(pages: list[dict], filename: str) -> dict:
    text = "\n".join(p["text"] for p in pages)
    insurer = _find(r"Insurer\s*:\s*([^\n]+)", text)
    policy_no = _find(r"Policy Number\s*:\s*([^\n]+)", text)
    named_insured = _find(r"Named Insured\s*:\s*([^\n]+)", text)
    term = _find(r"Policy Term\s*:\s*([^\n]+)", text)
    vehicle = _find(r"Vehicle\s*:\s*([^\n]+)", text)
    state = _find(r"Risk State\s*:\s*([^\n]+)", text)
    total = _find(r"(?:Final Total|Total Premium)\s*:\s*\$?([\d,]+(?:\.\d{2})?)", text, float)

    # Resolve each extracted field to the actual page containing its evidence.
    for field in [insurer, policy_no, named_insured, term, vehicle, state, total]:
        if field.get("evidence"):
            for page in pages:
                if field["evidence"] in page["text"]:
                    field["page"] = page["page"]
                    break

    coverages = []
    coverage_pattern = re.compile(
        r"^Coverage\s*:\s*(?P<name>[^|\n]+)\|\s*Limit\s*:\s*(?P<limit>[^|\n]+)\|\s*Deductible\s*:\s*(?P<ded>[^|\n]*)\|\s*Base Premium\s*:\s*\$?(?P<premium>[\d,]+(?:\.\d{2})?)",
        re.I | re.M,
    )
    for page in pages:
        for m in coverage_pattern.finditer(page["text"]):
            coverages.append({
                "source_name": m.group("name").strip(), "limit": m.group("limit").strip(),
                "deductible": m.group("ded").strip() or None, "base_premium": float(m.group("premium").replace(",", "")),
                "evidence": m.group(0), "page": page["page"], "confidence": 0.96,
            })

    adjustments = []
    adjustment_pattern = re.compile(r"^(Discount|Surcharge|Endorsement|Fee)\s*:\s*([^|\n]+)\|\s*Amount\s*:\s*([+-]?\$?[\d,]+(?:\.\d{2})?)", re.I | re.M)
    for page in pages:
        for m in adjustment_pattern.finditer(page["text"]):
            amount = float(m.group(3).replace("$", "").replace(",", ""))
            kind = m.group(1).title()
            if kind == "Discount": amount = -abs(amount)
            else: amount = abs(amount)
            adjustments.append({"type": kind, "name": m.group(2).strip(), "amount": amount,
                                "evidence": m.group(0), "page": page["page"], "confidence": 0.96})

    return {
        "filename": filename,
        "insurer": insurer, "policy_number": policy_no, "named_insured": named_insured,
        "policy_term": term, "vehicle": vehicle, "risk_state": state,
        "total_premium": total, "coverages": coverages, "adjustments": adjustments,
        "pages": pages, "review_notes": [],
    }
