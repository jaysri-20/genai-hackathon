import pandas as pd
from .premium_calculator import reconcile


def build_coverage_comparison(documents: list[dict]) -> pd.DataFrame:
    rows = []
    for doc in documents:
        insurer = doc.get("insurer", {}).get("value") or doc["filename"]
        for c in doc.get("coverages", []):
            rows.append({"Insurer": insurer, "Coverage": c.get("canonical_name", c["source_name"]),
                         "Source wording": c["source_name"], "Limit": c["limit"],
                         "Deductible": c["deductible"] or "MISSING - REVIEW",
                         "Base premium ($)": c["base_premium"], "Source page": c["page"]})
    return pd.DataFrame(rows)


def build_premium_comparison(documents: list[dict]) -> pd.DataFrame:
    rows = []
    for doc in documents:
        r = reconcile(doc)
        rows.append({"Insurer": doc.get("insurer", {}).get("value") or doc["filename"], **r})
    return pd.DataFrame(rows)
