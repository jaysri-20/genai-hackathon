from .premium_calculator import reconcile


def generate_insights(documents: list[dict]) -> list[str]:
    if not documents:
        return []
    results = [(d.get("insurer", {}).get("value") or d["filename"], reconcile(d), d) for d in documents]
    valid = [(n, r, d) for n, r, d in results if r["stated_total"] is not None]
    insights = []
    if valid:
        low = min(valid, key=lambda x: x[1]["stated_total"])
        high = max(valid, key=lambda x: x[1]["stated_total"])
        spread = round(high[1]["stated_total"] - low[1]["stated_total"], 2)
        insights.append(f"The displayed six-month totals range from ${low[1]['stated_total']:,.2f} ({low[0]}) to ${high[1]['stated_total']:,.2f} ({high[0]}), a spread of ${spread:,.2f}. This is a descriptive difference, not proof of rate competitiveness.")
        for name, r, _ in valid:
            if r["is_reconciled"]:
                insights.append(f"{name}: premium arithmetic reconciles exactly to the displayed total (${r['calculated_total']:,.2f}).")
            else:
                insights.append(f"{name}: premium arithmetic does not reconcile; calculated ${r['calculated_total']:,.2f} versus stated ${r['stated_total']:,.2f} (difference ${r['difference']:,.2f}). Human review required.")
    # Check duplicate adjustment labels within each document.
    for name, _, doc in results:
        endorsement_names = [a["name"].strip().lower() for a in doc.get("adjustments", []) if a["type"] == "Endorsement"]
        duplicates = sorted({x for x in endorsement_names if endorsement_names.count(x) > 1})
        if duplicates:
            insights.append(f"{name}: duplicate endorsement line(s) detected: {', '.join(duplicates)}. Confirm whether the charge is repeated or separately applicable.")
        if len(doc.get("coverages", [])) != 6:
            insights.append(f"{name}: expected six coverage rows, found {len(doc.get('coverages', []))}; verify document extraction.")
        missing = [c["source_name"] for c in doc.get("coverages", []) if not c.get("deductible")]
        if missing:
            insights.append(f"{name}: deductible missing for {', '.join(missing)}. Do not assume a value; request reviewer correction.")
    # Compare basic risk attributes before treating prices as like-for-like.
    for field, label in [("policy_term", "policy term"), ("vehicle", "vehicle"), ("risk_state", "risk state")]:
        values = {str(d.get(field, {}).get("value")).strip().lower() for d in documents if d.get(field, {}).get("value")}
        if len(values) > 1:
            insights.append(f"Like-for-like warning: {label} differs across uploaded documents. Investigate before interpreting premium differences.")
    return insights[:15]
