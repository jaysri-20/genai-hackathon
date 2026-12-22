from io import BytesIO
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet


def excel_bytes(coverage_df: pd.DataFrame, premium_df: pd.DataFrame) -> bytes:
    out = BytesIO()
    with pd.ExcelWriter(out, engine="openpyxl") as writer:
        coverage_df.to_excel(writer, index=False, sheet_name="Coverage comparison")
        premium_df.to_excel(writer, index=False, sheet_name="Premium reconciliation")
    return out.getvalue()


def pdf_bytes(coverage_df: pd.DataFrame, premium_df: pd.DataFrame, insights: list[str]) -> bytes:
    out = BytesIO()
    doc = SimpleDocTemplate(out, pagesize=landscape(letter), rightMargin=24, leftMargin=24, topMargin=24, bottomMargin=24)
    styles = getSampleStyleSheet()
    story = [Paragraph("Competitive Analysis - Declaration Comparison", styles["Title"]), Spacer(1, 12),
             Paragraph("Premium reconciliation", styles["Heading2"])]
    data = [list(premium_df.columns)] + premium_df.fillna("").astype(str).values.tolist()
    table = Table(data, repeatRows=1)
    table.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,0), colors.HexColor("#DCE6F1")), ("GRID", (0,0), (-1,-1), .4, colors.grey), ("FONTSIZE", (0,0), (-1,-1), 7), ("VALIGN", (0,0), (-1,-1), "TOP")]))
    story += [table, Spacer(1, 12), Paragraph("Evidence-backed observations", styles["Heading2"])]
    for item in insights:
        story.append(Paragraph("• " + item.replace("&", "&amp;"), styles["BodyText"]))
        story.append(Spacer(1, 5))
    story += [Spacer(1, 10), Paragraph("Coverage detail", styles["Heading2"])]
    cdata = [list(coverage_df.columns)] + coverage_df.fillna("").astype(str).values.tolist()
    ctable = Table(cdata, repeatRows=1)
    ctable.setStyle(TableStyle([("BACKGROUND", (0,0), (-1,0), colors.HexColor("#DCE6F1")), ("GRID", (0,0), (-1,-1), .4, colors.grey), ("FONTSIZE", (0,0), (-1,-1), 7)]))
    story.append(ctable)
    doc.build(story)
    return out.getvalue()
