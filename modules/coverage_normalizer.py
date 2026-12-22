"""Map common coverage wording to canonical comparison labels."""
ALIASES = {
    "Bodily Injury Liability": ["bodily injury", "bi liability", "bodily injury liability"],
    "Property Damage Liability": ["property damage", "pd liability", "property damage liability"],
    "Personal Injury Protection": ["personal injury protection", "pip"],
    "Uninsured/Underinsured Motorist": ["uninsured motorist", "underinsured motorist", "um/uim", "uninsured/underinsured motorist"],
    "Collision": ["collision"],
    "Comprehensive": ["comprehensive", "other than collision"],
}


def normalize_coverage(name: str) -> str:
    value = (name or "").strip().lower()
    for canonical, aliases in ALIASES.items():
        if any(alias in value for alias in aliases):
            return canonical
    return (name or "Unknown").strip()


def normalize_document(document: dict) -> dict:
    for coverage in document["coverages"]:
        coverage["canonical_name"] = normalize_coverage(coverage["source_name"])
    return document
