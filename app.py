import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from modules.pdf_extractor import extract_pdf_pages
from modules.field_extractor import extract_declaration
from modules.coverage_normalizer import normalize_document
from modules.premium_calculator import reconcile
from modules.comparison import build_coverage_comparison, build_premium_comparison
from modules.insights import generate_insights
from modules.report_generator import excel_bytes, pdf_bytes

st.set_page_config(page_title="Competitive Analysis AI Assistant", page_icon="🛡️", layout="wide", initial_sidebar_state="expanded")

# -----------------------------------------------------------------------------
# Theme and reusable UI helpers
# -----------------------------------------------------------------------------
BLUE = "#1769D2"
NAVY = "#071B38"
GREEN = "#16834A"
RED = "#D64545"
AMBER = "#C27A12"

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"] { font-family: Inter, sans-serif; }
.stApp { background: #F4F7FC; }
.block-container { padding-top: 1.25rem; padding-bottom: 2rem; max-width: 1600px; }
[data-testid="stSidebar"] { background: #071B38; }
[data-testid="stSidebar"] * { color: #F5F8FF !important; }
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p { color: #D7E4F8 !important; }
.brand { display:flex; gap:12px; align-items:center; padding: 8px 4px 22px; color:white; }
.brand-icon { width:42px;height:42px;border-radius:13px;background:#123E78;display:flex;align-items:center;justify-content:center;font-size:23px; }
.brand-title { font-size:15px;font-weight:800;line-height:1.2; }
.page-title { color:#10284B;font-weight:800;font-size:28px;letter-spacing:-.7px;margin:0 0 2px; }
.page-subtitle { color:#65758D;font-size:13px;margin-bottom:18px; }
.kpi { background:white;border:1px solid #E0E8F3;border-radius:14px;padding:15px 16px;min-height:105px;box-shadow:0 2px 8px rgba(16,42,77,.035); }
.kpi-label { color:#687A93;font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.45px; }
.kpi-value { color:#12294B;font-size:27px;font-weight:800;margin-top:6px; }
.kpi-note { color:#75849A;font-size:11px;margin-top:2px; }
.panel { background:white;border:1px solid #E0E8F3;border-radius:14px;padding:17px 18px;box-shadow:0 2px 8px rgba(16,42,77,.025); }
.panel-title { color:#132B4D;font-weight:750;font-size:15px;margin-bottom:10px; }
.muted { color:#718198;font-size:12px; }
.good { color:#16834A;font-weight:700; }
.bad { color:#C63E3E;font-weight:700; }
.warn { color:#A96B0B;font-weight:700; }
div[data-testid="stMetric"] { background:white;border:1px solid #E0E8F3;border-radius:13px;padding:12px 14px; }
.stButton button, .stDownloadButton button { border-radius:9px;font-weight:650; }
div[data-testid="stDataFrame"] { border:1px solid #E2E9F2;border-radius:10px;overflow:hidden; }
hr { border-color:#E4EAF2; }
</style>
""", unsafe_allow_html=True)


def page_header(title, subtitle, eyebrow=None):
    if eyebrow:
        st.caption(eyebrow.upper())
    st.markdown(f'<div class="page-title">{title}</div><div class="page-subtitle">{subtitle}</div>', unsafe_allow_html=True)


def kpi(label, value, note="", icon=""):
    st.markdown(f'<div class="kpi"><div class="kpi-label">{icon} {label}</div><div class="kpi-value">{value}</div><div class="kpi-note">{note}</div></div>', unsafe_allow_html=True)


def insurer_name(doc):
    return doc.get("insurer", {}).get("value") or doc.get("filename", "Unknown document")


def fmt_money(value):
    return "—" if value is None or pd.isna(value) else f"${float(value):,.2f}"


def evidence_line(field):
    if not field:
        return "Not extracted", 0, None, None
    return field.get("value") or "Not extracted", field.get("confidence", 0), field.get("evidence"), field.get("page")

# -----------------------------------------------------------------------------
# Sidebar navigation and upload flow
# -----------------------------------------------------------------------------
with st.sidebar:
    st.markdown('<div class="brand"><div class="brand-icon">🛡️</div><div class="brand-title">Competitive Analysis<br>AI Assistant</div></div>', unsafe_allow_html=True)
    st.markdown("<div style='font-size:10px;color:#8FA8C9;font-weight:700;letter-spacing:1px;margin:4px 0 8px'>WORKSPACE</div>", unsafe_allow_html=True)
    page = st.radio("Navigation", ["Upload & Extract", "Comparison Dashboard", "Document Details", "Insights & Analysis", "Review & Exceptions", "Export Report"], label_visibility="collapsed")
    st.markdown("<hr style='border-color:#24405F'>", unsafe_allow_html=True)
    uploads = st.file_uploader("Upload declaration PDFs", type=["pdf"], accept_multiple_files=True, help="Use synthetic or authorized, de-identified documents only.")
    use_ocr = st.checkbox("Enable OCR fallback", value=False)
    if uploads:
        st.caption(f"{len(uploads)} PDF(s) selected")
    process = st.button("⚡ Process documents", type="primary", use_container_width=True, disabled=not uploads)
    st.markdown("<div style='font-size:10px;color:#A9BCD5;margin-top:12px'>DECISION SUPPORT ONLY · NOT A BINDING QUOTE</div>", unsafe_allow_html=True)

if "documents" not in st.session_state:
    st.session_state.documents = []
if "processed_names" not in st.session_state:
    st.session_state.processed_names = []

if process:
    parsed_docs = []
    progress = st.progress(0, text="Reading declaration documents…")
    for i, uploaded in enumerate(uploads):
        try:
            pages = extract_pdf_pages(uploaded.getvalue(), use_ocr=use_ocr)
            parsed = normalize_document(extract_declaration(pages, uploaded.name))
            parsed_docs.append(parsed)
        except Exception as exc:
            st.error(f"Could not process {uploaded.name}: {exc}")
        progress.progress((i + 1) / len(uploads), text=f"Processed {i + 1} of {len(uploads)} documents")
    st.session_state.documents = parsed_docs
    st.session_state.processed_names = [u.name for u in uploads]
    progress.empty()
    st.success(f"Processed {len(parsed_docs)} declaration document(s).")

# Keep prior processed results visible when navigating pages.
documents = st.session_state.documents
if documents:
    premium_df = build_premium_comparison(documents)
    coverage_df = build_coverage_comparison(documents)
    insights = generate_insights(documents)
else:
    premium_df = pd.DataFrame()
    coverage_df = pd.DataFrame()
    insights = []

# -----------------------------------------------------------------------------
# PAGE 1 — Upload & Extract
# -----------------------------------------------------------------------------
if page == "Upload & Extract":
    page_header("Upload Declaration Pages", "Upload three or more auto declaration PDFs to extract, normalize and compare policy, coverage and premium details.", "Document ingestion")
    left, right = st.columns([1.55, 1])
    with left:
        st.markdown('<div class="panel"><div class="panel-title">📄 Declaration document intake</div><div class="muted">Use the uploader in the left sidebar to add PDF files. Select Process documents to start extraction.</div></div>', unsafe_allow_html=True)
        st.write("")
        if uploads:
            st.markdown("**Selected documents**")
            for f in uploads:
                st.write(f"📕 {f.name} · {f.size / 1024:.1f} KB")
        elif documents:
            st.markdown("**Previously processed documents**")
            for d in documents:
                st.write(f"📕 {d['filename']} · Extracted")
        else:
            st.info("No documents uploaded yet. Add the three synthetic declarations from `data/sample_declarations/`.")
    with right:
        st.markdown('<div class="panel"><div class="panel-title">✓ Supported extraction</div>• Policy and vehicle details<br>• Coverage limits and deductibles<br>• Base premium per coverage<br>• Discounts and surcharges<br>• Endorsements and policy fees<br>• Premium reconciliation and validation</div>', unsafe_allow_html=True)
        st.write("")
        st.markdown('<div class="panel"><div class="panel-title">🔒 Data handling</div><div class="muted">Use synthetic or separately approved, de-identified documents. Preserve source provenance and route uncertain values to human review.</div></div>', unsafe_allow_html=True)
    if documents:
        st.markdown("### Extraction status")
        rows = []
        for d in documents:
            rec = reconcile(d)
            rows.append({"Insurer": insurer_name(d), "File": d["filename"], "Coverage rows": len(d["coverages"]), "Premium": fmt_money(rec["stated_total"]), "Status": "Reconciled" if rec["is_reconciled"] else "Review required"})
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    st.caption("Tip: the four bundled sample PDFs include three clean benchmark declarations and one intentionally corrupted exception case.")

# -----------------------------------------------------------------------------
# PAGE 2 — Comparison dashboard
# -----------------------------------------------------------------------------
elif page == "Comparison Dashboard":
    page_header("Competitive Comparison Dashboard", "Side-by-side view of coverage, limits, deductibles and premium components.", "Portfolio overview")
    if not documents:
        st.info("Upload and process at least three declaration PDFs to populate the comparison dashboard.")
    else:
        results = [(insurer_name(d), reconcile(d), d) for d in documents]
        stated = [r[1]["stated_total"] for r in results if r[1]["stated_total"] is not None]
        spread = max(stated) - min(stated) if stated else 0
        reconciled = sum(1 for _, r, _ in results if r["is_reconciled"])
        coverage_count = min((len(d["coverages"]) for d in documents), default=0)
        cols = st.columns(5)
        with cols[0]: kpi("Insurers compared", str(len(documents)), "Uploaded declarations", "▣")
        with cols[1]: kpi("Coverage rows", str(coverage_count), "Per document target: 6", "◇")
        with cols[2]: kpi("Average premium", fmt_money(sum(stated)/len(stated) if stated else None), "Six-month displayed total", "$")
        with cols[3]: kpi("Premium spread", fmt_money(spread), "Highest minus lowest", "↗")
        with cols[4]: kpi("Reconciled", f"{reconciled}/{len(documents)}", "Arithmetic validation", "✓")
        st.write("")
        c1, c2 = st.columns([1.15, 1])
        with c1:
            st.markdown('<div class="panel"><div class="panel-title">Six-month total premium by insurer</div>', unsafe_allow_html=True)
            chart = premium_df.dropna(subset=["stated_total"]).copy()
            if not chart.empty:
                fig = px.bar(chart, x="Insurer", y="stated_total", text="stated_total", color="Insurer", color_discrete_sequence=["#1769D2", "#6B48C8", "#16834A"])
                fig.update_traces(texttemplate="$%{text:,.0f}", textposition="outside", marker_line_width=0)
                fig.update_layout(showlegend=False, height=310, margin=dict(l=10,r=10,t=15,b=10), yaxis_title="Premium ($)", xaxis_title="", plot_bgcolor="white", paper_bgcolor="white")
                st.plotly_chart(fig, use_container_width=True)
            st.markdown('</div>', unsafe_allow_html=True)
        with c2:
            st.markdown('<div class="panel"><div class="panel-title">Premium components by insurer</div>', unsafe_allow_html=True)
            comp = []
            for name, r, _ in results:
                comp.extend([{"Insurer":name,"Component":"Base coverage","Amount":r["base_coverage_premium"]},{"Insurer":name,"Component":"Discounts","Amount":r["discounts"]},{"Insurer":name,"Component":"Surcharges","Amount":r["surcharges"]},{"Insurer":name,"Component":"Endorsements","Amount":r["endorsements"]},{"Insurer":name,"Component":"Fees","Amount":r["fees"]}])
            comp_df = pd.DataFrame(comp)
            fig2 = px.bar(comp_df, x="Insurer", y="Amount", color="Component", barmode="relative", color_discrete_sequence=["#1769D2", "#16834A", "#F0A12B", "#8B5CC7", "#8391A5"])
            fig2.update_layout(height=310, margin=dict(l=10,r=10,t=15,b=10), yaxis_title="Amount ($)", xaxis_title="", plot_bgcolor="white", paper_bgcolor="white", legend_title="")
            st.plotly_chart(fig2, use_container_width=True)
            st.markdown('</div>', unsafe_allow_html=True)
        st.markdown("### Premium reconciliation")
        view = premium_df[["Insurer", "base_coverage_premium", "discounts", "surcharges", "endorsements", "fees", "calculated_total", "stated_total", "difference", "is_reconciled"]].copy()
        view.columns = ["Insurer", "Base premium", "Discounts", "Surcharges", "Endorsements", "Fees", "Calculated total", "Displayed total", "Difference", "Reconciled"]
        st.dataframe(view, use_container_width=True, hide_index=True)
        st.caption("Negative discount values represent reductions. A displayed premium comparison is not proof of like-for-like rate competitiveness.")

# -----------------------------------------------------------------------------
# PAGE 3 — Document details
# -----------------------------------------------------------------------------
elif page == "Document Details":
    page_header("Document Details", "Inspect extracted policy attributes, coverage rows, adjustments and source evidence.", "Policy-level inspection")
    if not documents:
        st.info("Process declaration PDFs to inspect their extracted fields.")
    else:
        names = [insurer_name(d) for d in documents]
        selected_name = st.selectbox("Select declaration", names, key="detail_document")
        doc = documents[names.index(selected_name)]
        rec = reconcile(doc)
        status_color = "green" if rec["is_reconciled"] else "red"
        st.markdown(f"### {selected_name}  ·  :{status_color}[{'Reconciled' if rec['is_reconciled'] else 'Review required'}]")
        t1, t2, t3, t4 = st.tabs(["Policy & vehicle info", "Coverages", "Adjustments & fees", "Extraction evidence"])
        with t1:
            fields = ["insurer", "policy_number", "named_insured", "policy_term", "vehicle", "risk_state"]
            rows=[]
            for key in fields:
                val, conf, ev, pg = evidence_line(doc.get(key))
                rows.append({"Field":key.replace("_"," ").title(),"Extracted value":val,"Confidence":f"{conf:.0%}","Source page":pg or "—"})
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
            st.markdown("#### Premium reconciliation")
            rec_df = pd.DataFrame([{"Component":"Base coverage premium","Amount":rec["base_coverage_premium"]},{"Component":"Discounts","Amount":rec["discounts"]},{"Component":"Surcharges","Amount":rec["surcharges"]},{"Component":"Endorsements","Amount":rec["endorsements"]},{"Component":"Policy fees","Amount":rec["fees"]},{"Component":"Calculated total","Amount":rec["calculated_total"]},{"Component":"Displayed total","Amount":rec["stated_total"]}])
            st.dataframe(rec_df, use_container_width=True, hide_index=True)
        with t2:
            cov = pd.DataFrame([{"Coverage":c.get("canonical_name",c["source_name"]),"Source wording":c["source_name"],"Limit":c["limit"],"Deductible":c["deductible"] or "MISSING — REVIEW","Base premium":c["base_premium"],"Page":c["page"],"Confidence":f"{c.get('confidence',0):.0%}"} for c in doc["coverages"]])
            st.dataframe(cov, use_container_width=True, hide_index=True)
        with t3:
            adj = pd.DataFrame([{"Type":a["type"],"Adjustment":a["name"],"Amount":a["amount"],"Page":a["page"],"Evidence":a["evidence"]} for a in doc["adjustments"]])
            st.dataframe(adj, use_container_width=True, hide_index=True)
        with t4:
            for key in ["insurer", "policy_number", "named_insured", "policy_term", "vehicle", "risk_state", "total_premium"]:
                field=doc.get(key,{})
                with st.expander(f"{key.replace('_',' ').title()} · page {field.get('page') or 'unknown'} · confidence {field.get('confidence',0):.0%}"):
                    st.write(f"**Value:** {field.get('value')}")
                    st.code(field.get("evidence") or "No source evidence extracted")
            for c in doc["coverages"]:
                with st.expander(f"{c['source_name']} · page {c['page']}"):
                    st.write(f"Normalized as: {c.get('canonical_name')} · Limit: {c['limit']} · Deductible: {c['deductible'] or 'MISSING'} · Base premium: ${c['base_premium']:,.2f}")
                    st.code(c["evidence"])

# -----------------------------------------------------------------------------
# PAGE 4 — Insights and analysis
# -----------------------------------------------------------------------------
elif page == "Insights & Analysis":
    page_header("Competitive Intelligence Insights", "Evidence-backed observations from the uploaded declaration pages. Separate facts from hypotheses.", "Analysis workspace")
    if not documents:
        st.info("Process at least three declarations to generate comparison insights.")
    else:
        st.markdown("### Key observations")
        icons = ["🏆", "✓", "⚠️", "▤", "🔎"]
        for i, insight in enumerate(insights):
            st.markdown(f'<div class="panel" style="margin-bottom:10px"><b>{icons[i % len(icons)]} Observation {i+1}</b><br><span style="color:#40536D;font-size:13px">{insight}</span></div>', unsafe_allow_html=True)
        st.markdown("### Premium component comparison")
        comp=[]
        for _, row in premium_df.iterrows():
            for key,label in [("base_coverage_premium","Base premium"),("discounts","Discounts"),("surcharges","Surcharges"),("endorsements","Endorsements"),("fees","Fees")]:
                comp.append({"Insurer":row["Insurer"],"Component":label,"Amount":row[key]})
        cf=pd.DataFrame(comp)
        fig=px.bar(cf,x="Insurer",y="Amount",color="Component",barmode="group",color_discrete_sequence=["#1769D2","#16834A","#F0A12B","#8B5CC7","#8391A5"])
        fig.update_layout(height=360,plot_bgcolor="white",paper_bgcolor="white",margin=dict(l=10,r=10,t=20,b=10),legend_title="")
        st.plotly_chart(fig,use_container_width=True)
        st.info("Interpretation boundary: observed premium differences do not establish causation or insurer superiority. Driver explanations require aligned driver, claims, discount eligibility and underwriting inputs.")

# -----------------------------------------------------------------------------
# PAGE 5 — Review and exceptions
# -----------------------------------------------------------------------------
elif page == "Review & Exceptions":
    page_header("Review & Exceptions", "Resolve missing, inconsistent or low-confidence data before relying on the comparison.", "Human-in-the-loop controls")
    if not documents:
        st.info("Process declarations to populate the review queue.")
    else:
        exception_rows=[]
        for di,d in enumerate(documents):
            rec=reconcile(d)
            for ci,c in enumerate(d["coverages"]):
                if not c.get("deductible"):
                    exception_rows.append({"Document":insurer_name(d),"Issue":"Missing deductible","Details":c["source_name"],"Page":c["page"],"Type":"deductible","doc_index":di,"coverage_index":ci})
            if rec["stated_total"] is None or not rec["is_reconciled"]:
                exception_rows.append({"Document":insurer_name(d),"Issue":"Premium total mismatch or missing","Details":f"Calculated {fmt_money(rec['calculated_total'])}; displayed {fmt_money(rec['stated_total'])}; difference {fmt_money(rec['difference'])}","Page":d.get("total_premium",{}).get("page"),"Type":"premium","doc_index":di,"coverage_index":None})
            if len(d["coverages"]) != 6:
                exception_rows.append({"Document":insurer_name(d),"Issue":"Coverage count mismatch","Details":f"Expected 6; extracted {len(d['coverages'])}","Page":"—","Type":"coverage_count","doc_index":di,"coverage_index":None})
            labels=[a["name"].strip().lower() for a in d.get("adjustments",[]) if a["type"]=="Endorsement"]
            for label in sorted(set(x for x in labels if labels.count(x)>1)):
                exception_rows.append({"Document":insurer_name(d),"Issue":"Possible duplicate endorsement","Details":label,"Page":"—","Type":"duplicate","doc_index":di,"coverage_index":None})
        st.metric("Open review items",len(exception_rows))
        if exception_rows:
            display=pd.DataFrame([{k:v for k,v in x.items() if k not in ["doc_index","coverage_index","Type"]} for x in exception_rows])
            st.dataframe(display,use_container_width=True,hide_index=True)
            st.markdown("### Reviewer correction")
            selected_issue=st.selectbox("Select an exception",list(range(len(exception_rows))),format_func=lambda i:f"{exception_rows[i]['Document']} — {exception_rows[i]['Issue']} — {exception_rows[i]['Details']}",key="exception_selector")
            if selected_issue is not None:
                issue=exception_rows[selected_issue]
                doc=documents[issue["doc_index"]]
                if issue["Type"]=="deductible":
                    ci=issue["coverage_index"]
                    st.write(f"Coverage: **{doc['coverages'][ci]['source_name']}** · Source page {doc['coverages'][ci]['page']}")
                    corrected=st.text_input("Reviewer-confirmed deductible",key=f"review_deductible_{issue['doc_index']}_{ci}",placeholder="e.g. $500")
                    if st.button("Apply correction",type="primary"):
                        if corrected.strip():
                            old=doc["coverages"][ci].get("deductible")
                            doc["coverages"][ci]["deductible"]=corrected.strip()
                            doc["coverages"][ci]["reviewer_corrected"]=True
                            doc["coverages"][ci]["original_extracted_value"]=old
                            st.success("Correction applied in this session. Verify against the source PDF; the original evidence is retained.")
                            st.rerun()
                        else:
                            st.error("Enter a reviewer-confirmed value.")
                elif issue["Type"]=="premium":
                    st.warning("A total mismatch cannot be silently corrected. Verify the source document and its adjustment lines. The extracted displayed total is retained.")
                    st.write(f"Calculated: {fmt_money(reconcile(doc)['calculated_total'])} · Displayed: {fmt_money(reconcile(doc)['stated_total'])}")
                else:
                    st.warning("Review the source page and correct the source or extraction rule before accepting this document.")
        else:
            st.success("No exceptions detected in the current documents.")

# -----------------------------------------------------------------------------
# PAGE 6 — Export
# -----------------------------------------------------------------------------
elif page == "Export Report":
    page_header("Export Comparison Report", "Download the Product/Pricing-ready comparison with premium reconciliation and evidence-linked findings.", "Reporting")
    if not documents:
        st.info("Process declaration PDFs before exporting a report.")
    else:
        st.markdown("### Report contents")
        l,r=st.columns([1.1,1])
        with l:
            st.markdown('<div class="panel">✓ Policy and vehicle summary<br>✓ Side-by-side coverage comparison<br>✓ Premium breakdown: base, discounts, surcharges, endorsements and fees<br>✓ Reconciliation results<br>✓ Competitive observations and caveats<br>✓ Exception and reviewer-action status</div>',unsafe_allow_html=True)
        with r:
            st.markdown('<div class="panel"><div class="panel-title">Export options</div><div class="muted">Choose a format to download the current session comparison.</div></div>',unsafe_allow_html=True)
            st.write("")
            st.download_button("📗 Download Excel report (.xlsx)",excel_bytes(coverage_df,premium_df),file_name="competitive_analysis_comparison.xlsx",mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",use_container_width=True,type="primary")
            st.download_button("📕 Download PDF report (.pdf)",pdf_bytes(coverage_df,premium_df,insights),file_name="competitive_analysis_report.pdf",mime="application/pdf",use_container_width=True)
        st.markdown("### Export preview")
        st.dataframe(premium_df,use_container_width=True,hide_index=True)
        st.caption("Reports are generated from the currently processed in-session documents. Validate exceptions and reviewer corrections before external use.")

st.markdown("<hr><div style='color:#8492A6;font-size:10px'>COMPETITIVE ANALYSIS AI ASSISTANT · SYNTHETIC / AUTHORIZED DATA ONLY · DECISION SUPPORT, NOT A BINDING QUOTE OR PRODUCT APPROVAL</div>",unsafe_allow_html=True)
