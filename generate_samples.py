"""Generate fictional benchmark declarations used to demo the prototype."""
from pathlib import Path
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

OUT = Path(__file__).parent / "data" / "sample_declarations"
OUT.mkdir(parents=True, exist_ok=True)

# Values are illustrative and synthetic. Components are constructed to match totals.
SAMPLES = [
    ("Colton Creek", "CC-TEST-001", [150, 80, 65, 55, 170, 120], ["$50,000/$100,000", "$50,000", "$5,000", "$50,000/$100,000", "$500", "$500"], [-30, -20, -15], 25, 40, 7, 697),
    ("Highland Ridge", "HR-TEST-002", [180, 95, 75, 70, 210, 150], ["$50,000/$100,000", "$50,000", "$5,000", "$50,000/$100,000", "$500", "$500"], [-25, -15, -12], 30, 40, 5, 838),
    ("River Valley", "RV-TEST-003", [125, 65, 50, 45, 145, 100], ["$50,000/$100,000", "$50,000", "$5,000", "$50,000/$100,000", "$500", "$500"], [-25, -15, -10], 20, 35, 5, 585),
]
# The sample premiums above are adjusted below so each exact benchmark total is met.
COVERAGES = ["Bodily Injury Liability", "Property Damage Liability", "Personal Injury Protection", "Uninsured/Underinsured Motorist", "Collision", "Other Than Collision"]

def make_page(insurer, policy, bases, limits, discounts, surcharge, endorsements, fee, total, corrupted=False):
    # Derive a balanced first coverage base premium so the displayed total reconciles.
    target_base = total - sum(discounts) - surcharge - endorsements - fee
    bases = list(bases)
    bases[0] = round(target_base - sum(bases[1:]), 2)
    path = OUT / (insurer.lower().replace(" ", "_") + ("_corrupted" if corrupted else "") + ".pdf")
    c = canvas.Canvas(str(path), pagesize=letter)
    y = 755
    lines = ["SYNTHETIC AUTO INSURANCE DECLARATION PAGE", f"Insurer: {insurer}", f"Policy Number: {policy}", "Named Insured: SAMPLE CUSTOMER (FICTIONAL)", "Policy Term: 01/01/2026 - 07/01/2026 (Six months)", "Vehicle: 2022 Toyota Camry", "Risk State: Texas", "", "COVERAGES"]
    for i, name in enumerate(COVERAGES):
        deductible = "" if corrupted and i == 4 else ("$0" if i < 4 else "$500")
        lines.append(f"Coverage: {name} | Limit: {limits[i]} | Deductible: {deductible} | Base Premium: ${bases[i]:.2f}")
    lines += ["", "PREMIUM ADJUSTMENTS", f"Discount: Safe-driver | Amount: ${abs(discounts[0]):.2f}", f"Discount: Multi-policy | Amount: ${abs(discounts[1]):.2f}", f"Discount: Autopay | Amount: ${abs(discounts[2]):.2f}", f"Surcharge: At-fault accident | Amount: ${surcharge:.2f}", f"Endorsement: Roadside assistance | Amount: ${round(endorsements/2,2):.2f}", f"Endorsement: Rental reimbursement | Amount: ${round(endorsements-endorsements/2,2):.2f}", f"Fee: Policy fee | Amount: ${fee:.2f}", f"Final Total: ${total + (25 if corrupted else 0):.2f}"]
    for line in lines:
        c.setFont("Helvetica", 9)
        c.drawString(45, y, line[:115])
        y -= 17
        if y < 45:
            c.showPage(); y = 755
    c.save()
    print(path)

for row in SAMPLES:
    make_page(*row)
# Deliberately corrupted River Valley copy: missing deductible and contradictory total.
make_page(*SAMPLES[2], corrupted=True)
