"""Premium arithmetic and exception checks. Discounts are represented as negatives."""

def reconcile(document: dict, tolerance: float = 0.01) -> dict:
    base = sum(c["base_premium"] for c in document.get("coverages", []))
    discounts = sum(a["amount"] for a in document.get("adjustments", []) if a["type"] == "Discount")
    surcharge = sum(a["amount"] for a in document.get("adjustments", []) if a["type"] == "Surcharge")
    endorsements = sum(a["amount"] for a in document.get("adjustments", []) if a["type"] == "Endorsement")
    fees = sum(a["amount"] for a in document.get("adjustments", []) if a["type"] == "Fee")
    calculated = base + discounts + surcharge + endorsements + fees
    stated = document.get("total_premium", {}).get("value")
    difference = None if stated is None else round(calculated - stated, 2)
    return {"base_coverage_premium": round(base, 2), "discounts": round(discounts, 2),
            "surcharges": round(surcharge, 2), "endorsements": round(endorsements, 2),
            "fees": round(fees, 2), "calculated_total": round(calculated, 2),
            "stated_total": stated, "difference": difference,
            "is_reconciled": stated is not None and abs(difference) <= tolerance}
