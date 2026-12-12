"""ESG Analyser — jurisdiction-aware screening UI. The rules live in esg_analyser."""

from __future__ import annotations

import html
import os

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from esg_analyser.analyse import analyse, default_profile
from esg_analyser.pdf import PdfReadError, pages_from_bytes
from esg_analyser.regulations import (
    CBAM_GOODS,
    CBAM_MASS_GOODS,
    LAST_REVIEWED,
    NO,
    NOT_SURE,
    STATUS_STYLE,
    YES,
    results_to_dataframe,
)

st.set_page_config(
    page_title="ESG Analyser — EU, UAE and India",
    page_icon="🌿",
    layout="wide",
    initial_sidebar_state="expanded",
)

GREEN = "#0C7C43"
EMERALD = "#17A05F"
INK = "#10201A"
MUTED = "#59635C"
TRACK = "#EDF1EE"
AMBER = "#E0BC6B"


def load_css(path: str = "style.css") -> None:
    if os.path.exists(path):
        with open(path, encoding="utf-8") as handle:
            st.markdown(f"<style>{handle.read()}</style>", unsafe_allow_html=True)


load_css()


@st.cache_data(show_spinner=False)
def cached_pages(data: bytes):
    return pages_from_bytes(data)


def metric_card(label: str, value_html: str, note: str) -> None:
    st.markdown(
        f'<div class="metric-card"><div class="metric-label">{label}</div>'
        f"{value_html}<div class=\"metric-note\">{note}</div></div>",
        unsafe_allow_html=True,
    )


def ring_html(score: int) -> str:
    deg = round(score * 3.6)
    return (
        f'<div class="ring" style="background:conic-gradient({EMERALD} {deg}deg, #CFE7D8 {deg}deg 360deg);">'
        f'<div class="ring-hole"><span class="ring-num">{score}</span>'
        f'<span class="ring-den">/100</span></div></div>'
    )


def plot_radar(pillar_scores: dict[str, int]):
    categories = list(pillar_scores)
    values = list(pillar_scores.values())
    fig = go.Figure()
    fig.add_trace(
        go.Scatterpolar(
            r=values + [values[0]],
            theta=categories + [categories[0]],
            fill="toself",
            fillcolor="rgba(23,160,95,0.18)",
            line=dict(color=EMERALD, width=2.5),
            marker=dict(color=GREEN, size=6),
        )
    )
    fig.update_layout(
        polar=dict(
            bgcolor="rgba(0,0,0,0)",
            radialaxis=dict(visible=True, range=[0, 100], gridcolor="#E9EEEB", tickfont=dict(color="#8A968E", size=10)),
            angularaxis=dict(gridcolor="#E4EAE6", tickfont=dict(color=MUTED, size=12)),
        ),
        showlegend=False,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Hanken Grotesk", color=MUTED),
        height=360,
        margin=dict(l=50, r=50, t=30, b=30),
    )
    return fig


def plot_frameworks(names: list[str], values: list[int]):
    fig = go.Figure(
        go.Bar(
            x=values[::-1],
            y=names[::-1],
            orientation="h",
            marker=dict(color=[EMERALD if value >= 50 else AMBER for value in values[::-1]], cornerradius=5),
            text=[f"{value}%" for value in values[::-1]],
            textposition="outside",
            textfont=dict(family="Hanken Grotesk", size=13, color=INK),
        )
    )
    fig.update_layout(
        xaxis=dict(range=[0, 118], gridcolor=TRACK, zeroline=False, tickfont=dict(color="#8A968E", size=11)),
        yaxis=dict(tickfont=dict(color=INK, size=13)),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Hanken Grotesk", color=MUTED),
        height=360,
        margin=dict(l=10, r=20, t=30, b=30),
        bargap=0.45,
    )
    return fig


with st.sidebar:
    st.markdown(
        '<div class="side-logo"><div class="side-logo-mark">E</div>'
        '<div><div class="side-logo-name">ESG Analyser</div>'
        '<div class="side-logo-sub">EU · UAE · India</div></div></div>',
        unsafe_allow_html=True,
    )
    focus = st.radio(
        "Jurisdiction focus",
        ["Auto-detect", "European Union", "United Arab Emirates", "India"],
        help="Auto-detect scores only the regimes the PDF names. A focus adds that jurisdiction's readiness checks.",
    )
    st.markdown('<div class="side-heading">Regulatory profile</div>', unsafe_allow_html=True)
    with st.expander("Answer to check which rules may apply", expanded=False):
        hq = st.radio("Where is the group headquartered?", ["Outside the EU", "Inside the EU", NOT_SURE], key="hq")
        employees_1000, turnover_450 = NOT_SURE, NOT_SURE
        eu_turnover_450, eu_subsidiary_200, eu_branch_200 = NOT_SURE, NOT_SURE, NOT_SURE
        if hq == "Inside the EU":
            employees_1000 = st.radio("Average more than 1,000 employees?", [YES, NO, NOT_SURE], index=2, key="emp")
            turnover_450 = st.radio("Net turnover above €450 million?", [YES, NO, NOT_SURE], index=2, key="to")
        elif hq == "Outside the EU":
            eu_turnover_450 = st.radio(
                "EU net turnover above €450m in each of the last two years?",
                [YES, NO, NOT_SURE],
                index=2,
                key="eu450",
            )
            if eu_turnover_450 == YES:
                eu_subsidiary_200 = st.radio(
                    "Any EU subsidiary with turnover above €200m last year?",
                    [YES, NO, NOT_SURE],
                    index=2,
                    key="sub",
                )
                if eu_subsidiary_200 == NO:
                    eu_branch_200 = st.radio(
                        "Any EU branch with turnover above €200m last year?",
                        [YES, NO, NOT_SURE],
                        index=2,
                        key="branch",
                    )
        operates_in_uae = st.radio("Operations in the UAE, including free zones?", [YES, NO, NOT_SURE], index=2, key="uae")
        exports_to_eu = st.radio("Do you export physical goods to the EU?", [YES, NO, NOT_SURE], index=2, key="exports")
        cbam_goods, cbam_tonnage = [], NOT_SURE
        if exports_to_eu == YES:
            cbam_goods = st.multiselect("Which of these do you export to the EU?", CBAM_GOODS, key="goods")
            if any(good in CBAM_MASS_GOODS for good in cbam_goods):
                cbam_tonnage = st.radio(
                    "Roughly how much of those goods per year?",
                    ["Less than 50 tonnes a year", "More than 50 tonnes a year", NOT_SURE],
                    index=2,
                    key="tonnage",
                )
        listed_in_india = st.radio("Listed in India?", [YES, NO, NOT_SURE], index=2, key="india")
        india_band = NOT_SURE
        if listed_in_india == YES:
            india_band = st.selectbox(
                "Market-capitalisation rank",
                ["Not sure", "Top 150", "Top 250", "Top 500", "Top 1000", "Outside the top 1000"],
                key="band",
            )
        st.caption(f"Rules last reviewed {LAST_REVIEWED}. Screening only, not legal advice.")

    profile = default_profile() | {
        "hq": hq,
        "employees_1000": employees_1000,
        "turnover_450": turnover_450,
        "eu_turnover_450": eu_turnover_450,
        "eu_subsidiary_200": eu_subsidiary_200,
        "eu_branch_200": eu_branch_200,
        "exports_to_eu": exports_to_eu,
        "cbam_goods": cbam_goods,
        "cbam_tonnage": cbam_tonnage,
        "operates_in_uae": operates_in_uae,
        "listed_in_india": listed_in_india,
        "india_band": india_band,
    }
    st.markdown(
        '<div class="side-note"><div class="side-note-title">Rule-based engine</div>'
        '<div class="side-note-body">In-session screen. No API key. Not an assurance opinion. '
        "ESRS 2 and E1 datapoints, EU-language terms and the crosswalk are in this version. "
        "XBRL tagging is draft.</div></div>",
        unsafe_allow_html=True,
    )

st.markdown(
    '<div class="hero" style="background-image: radial-gradient(circle at 20% 0%, rgba(23,160,95,.5), transparent 50%), linear-gradient(135deg, #0B4A2C, #0C7C43);">'
    '<div class="eyebrow">EU · UAE · India</div>'
    "<h1>Screen the regime the report actually claims.</h1>"
    "<p>Upload a sustainability PDF. The summary follows CSRD/ESRS, IFRS S1/S2, ADX and DFM guidance, "
    "or SEBI BRSR when the document names them. It does not assign every report a CSRD score.</p>"
    "</div>",
    unsafe_allow_html=True,
)
st.markdown(
    '<div class="tag-row">'
    '<span class="tag">CSRD / ESRS</span><span class="tag">IFRS S1/S2</span>'
    '<span class="tag">SEBI BRSR</span><span class="tag">ADX · DFM</span>'
    '<span class="tag">Directive 2024/825</span>'
    "</div>",
    unsafe_allow_html=True,
)

uploaded = st.file_uploader(
    "Upload a sustainability report PDF",
    type=["pdf"],
    help="Text PDFs work best. Scanned pages and password-protected files are rejected.",
    label_visibility="collapsed",
)

if uploaded is None:
    columns = st.columns(3)
    steps = [
        ("01", "Upload", "A CSRD statement, a UAE ESG report, or an Indian BRSR."),
        ("02", "Detect", "Word-boundary checks name the regimes the PDF actually uses."),
        ("03", "Read the quote", "Every gap and claim keeps the sentence and the page."),
    ]
    for column, (num, title, body) in zip(columns, steps):
        with column:
            st.markdown(
                f'<div class="step-card"><div class="step-num">{num}</div>'
                f'<div class="step-title">{title}</div><div class="step-body">{body}</div></div>',
                unsafe_allow_html=True,
            )
    st.markdown(
        '<div class="footer-note">Processed in-session. Reports are not stored. '
        f"Rules last reviewed {LAST_REVIEWED}.</div>",
        unsafe_allow_html=True,
    )
    st.stop()

with st.status("Reading the report…", expanded=True) as status:
    try:
        pages = cached_pages(uploaded.getvalue())
    except PdfReadError as exc:
        status.update(label="Could not read the PDF", state="error")
        st.error(str(exc))
        st.stop()
    if sum(len(item.norm) for item in pages) < 300:
        status.update(label="No usable text", state="error")
        st.error("Almost no text was extracted. This is usually a scanned PDF. Use a text-based PDF.")
        st.stop()
    result = analyse(pages, profile, focus=focus)
    status.update(label=f"Screened {uploaded.name}", state="complete", expanded=False)

risk_class = {"Low": "deep", "Medium": "amber", "High": "red"}[result.claim_risk]
claimed_names = ", ".join(item.framework.name for item in result.claimed) or "None detected"
high_claims = sum(1 for claim in result.claims if claim.risk == "High")
high_gaps = sum(1 for gap in result.gaps if gap.severity == "High")

c1, c2, c3, c4 = st.columns([1.35, 1, 1, 1])
with c1:
    st.markdown(
        '<div class="metric-card mint" style="display:flex; gap:18px; align-items:center;">'
        f"{ring_html(result.maturity)}"
        '<div><div class="metric-label">Vocabulary coverage</div>'
        f'<div class="metric-value deep">{result.band}</div>'
        f'<div class="metric-note">Grade {result.grade} · {html.escape(result.span_label)}</div></div></div>',
        unsafe_allow_html=True,
    )
with c2:
    metric_card("Regimes named in the PDF", f'<div class="metric-value">{len(result.claimed)}</div>', html.escape(claimed_names))
with c3:
    metric_card(
        "Generic green claims",
        f'<div class="metric-value {risk_class}">{result.claim_risk}</div>',
        f"{high_claims} without nearby evidence",
    )
with c4:
    metric_card("Disclosure gaps", f'<div class="metric-value">{len(result.gaps)}</div>', f"{high_gaps} high severity")

st.caption(html.escape(result.summary))

chips = "".join(
    f'<span class="tag">{html.escape(item.framework.name)}</span>' for item in result.claimed
) or '<span class="tag">No named regime</span>'
st.markdown(f'<div class="tag-row">{chips}</div>', unsafe_allow_html=True)

tab_dash, tab_gaps, tab_claims, tab_esrs, tab_cross, tab_brsr, tab_ghg, tab_reg, tab_text = st.tabs(
    [
        "Dashboard",
        "Disclosure gaps",
        "Claims review",
        "ESRS",
        "Crosswalk",
        "BRSR",
        "GHG and assurance",
        "Regulatory check",
        "Extracted text",
    ]
)

with tab_dash:
    left, right = st.columns(2)
    with left:
        st.markdown('<div class="panel-title">Vocabulary inside the screened section</div>', unsafe_allow_html=True)
        st.plotly_chart(plot_radar(result.pillars), width="stretch")
    with right:
        st.markdown('<div class="panel-title">Coverage of regimes the report names</div>', unsafe_allow_html=True)
        if result.claimed:
            st.plotly_chart(
                plot_frameworks([item.framework.name for item in result.claimed], [item.coverage for item in result.claimed]),
                width="stretch",
            )
        else:
            st.info("No CSRD, IFRS, GRI, BRSR or exchange guide was named. Coverage is not invented for a regime the PDF does not claim.")
    st.markdown(
        '<div class="exec-panel"><div class="panel-title">Executive summary</div>'
        f"<p>{html.escape(result.summary)}</p></div>",
        unsafe_allow_html=True,
    )
    recs = "".join(
        f'<div class="rec-item"><span class="rec-num">{index:02d}</span><span>{html.escape(text)}</span></div>'
        for index, text in enumerate(result.recommendations, start=1)
    )
    st.markdown(f'<div class="panel"><div class="panel-title">Recommended next actions</div>{recs}</div>', unsafe_allow_html=True)
    framework_rows = []
    for item in result.frameworks:
        if not item.claimed and item.framework.jurisdiction not in {focus, "Global"} and focus != "Auto-detect":
            continue
        if not item.claimed and focus == "Auto-detect":
            continue
        hit = item.hits[0] if item.hits else None
        framework_rows.append(
            {
                "Regime": item.framework.name,
                "Claimed": "Yes" if item.claimed else "Not mentioned",
                "Coverage": item.coverage if item.claimed else "",
                "Binding": item.framework.binding,
                "Page": "" if hit is None else str(hit.page),
                "Evidence": "" if hit is None else hit.sentence,
                "Source": item.framework.source_url,
            }
        )
    if framework_rows:
        st.dataframe(pd.DataFrame(framework_rows), width="stretch", hide_index=True)

with tab_gaps:
    if not result.gaps:
        st.success("No rule-based disclosure gaps for the regimes this report claims.")
    else:
        gap_df = pd.DataFrame(
            [
                {
                    "Severity": gap.severity,
                    "Gap": gap.title,
                    "Regime": gap.regime,
                    "Page": "" if not gap.page else str(gap.page),
                    "Evidence": gap.sentence,
                    "Recommendation": gap.recommendation,
                }
                for gap in result.gaps
            ]
        )
        st.dataframe(gap_df, width="stretch", hide_index=True)
        st.download_button("Download gaps CSV", gap_df.to_csv(index=False).encode(), "esg_disclosure_gaps.csv", "text/csv")

with tab_claims:
    st.caption(
        "Generic claims are read against Directive (EU) 2024/825, in application since 27 September 2026. "
        "A national target, a third-party rating, or a non-environmental use of the same words is a different row. "
        "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32024L0825"
    )
    if not result.claims:
        st.success("None of the watched claim phrases were found.")
    else:
        claim_df = pd.DataFrame(
            [
                {
                    "Risk": claim.risk,
                    "Type": claim.claim_type,
                    "Phrase": claim.phrase,
                    "Page": claim.page,
                    "Sentence": claim.sentence,
                    "Why": claim.reason,
                }
                for claim in result.claims
            ]
        )
        st.dataframe(claim_df, width="stretch", hide_index=True)
        st.download_button("Download claims CSV", claim_df.to_csv(index=False).encode(), "green_claims_review.csv", "text/csv")

with tab_esrs:
    st.caption(f"Report language: {result.language}. {result.esrs_version}")
    st.caption(
        "Statuses follow Delegated Regulation (EU) 2026/1563: evidenced, thin, not material, "
        "phase-in omitted, not addressed. XBRL tagging is draft and not mandatory. "
        "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32026R1563"
    )
    if result.material_topics:
        st.markdown('<div class="panel-title">Topics read from the materiality disclosure</div>', unsafe_allow_html=True)
        st.dataframe(pd.DataFrame(result.material_topics), width="stretch", hide_index=True)
    if not result.esrs_topics and not result.datapoints:
        st.info("CSRD/ESRS is not claimed, so ESRS topics are not scored. Naming IFRS S1 is not treated as ESRS S1.")
    else:
        if result.esrs_topics:
            esrs_df = pd.DataFrame(result.esrs_topics)
            st.dataframe(esrs_df, width="stretch", hide_index=True)
            st.download_button("Download ESRS topics CSV", esrs_df.to_csv(index=False).encode(), "esrs_topic_coverage.csv", "text/csv")
        if result.datapoints:
            st.markdown('<div class="panel-title">ESRS 2 and E1 datapoints</div>', unsafe_allow_html=True)
            dp_df = pd.DataFrame(result.datapoints)
            st.dataframe(dp_df, width="stretch", hide_index=True)
            st.download_button("Download ESRS datapoints CSV", dp_df.to_csv(index=False).encode(), "esrs_datapoints.csv", "text/csv")

with tab_cross:
    st.caption(
        "One row per finding. Equivalence is filled in only where a standard-setter has said so. "
        "BRSR cells are a thematic overlap, not a SEBI equivalence. "
        "GHG scopes: https://www.ifrs.org/news-and-events/news/2025/06/gri-102-ifrs-s2-reporting-and-equivalence/"
    )
    if not result.crosswalk:
        st.info("No findings to crosswalk yet.")
    else:
        cross_df = pd.DataFrame(result.crosswalk)
        st.dataframe(cross_df, width="stretch", hide_index=True)
        st.download_button("Download crosswalk CSV", cross_df.to_csv(index=False).encode(), "framework_crosswalk.csv", "text/csv")

with tab_brsr:
    brsr = result.brsr
    if not brsr.detected:
        st.info("This PDF does not name BRSR, NGRBC, or a Business Responsibility and Sustainability Report.")
    else:
        st.markdown(
            f'<div class="panel"><div class="panel-title">BRSR Core attribute coverage</div>'
            f"<p>{brsr.coverage}% of the nine attributes are mentioned. "
            "A row is Disclosed when the attribute's sentence also contains a number.</p></div>",
            unsafe_allow_html=True,
        )
        section_df = pd.DataFrame([{"Section": name, "Found": "Yes" if found else "No"} for name, found in brsr.sections.items()])
        principle_df = pd.DataFrame([{"Principle": key, "Found": "Yes" if found else "No"} for key, found in brsr.principles.items()])
        left, right = st.columns(2)
        with left:
            st.dataframe(section_df, width="stretch", hide_index=True)
        with right:
            st.dataframe(principle_df, width="stretch", hide_index=True)
        core_df = pd.DataFrame(
            [
                {
                    "Attribute": row.attribute,
                    "Status": row.status,
                    "Value": row.value,
                    "Page": "" if not row.page else str(row.page),
                    "Sentence": row.sentence,
                }
                for row in brsr.core
            ]
        )
        st.dataframe(core_df, width="stretch", hide_index=True)
        st.caption(
            "Value-chain disclosure is "
            + ("mentioned." if brsr.value_chain_mentioned else "not mentioned.")
            + " From FY2025-26 it is voluntary for the top 250. Source: SEBI LODR Master Circular, updated 30 January 2026."
        )
        st.download_button("Download BRSR Core CSV", core_df.to_csv(index=False).encode(), "brsr_core_coverage.csv", "text/csv")

with tab_ghg:
    st.caption(
        "Figures are taken from sentences that already contain the scope and a unit. "
        "The GHG Protocol corporate standard is under revision, with a consolidated consultation targeted for Q2 2027, "
        "so these rows are what the report says, not a score against a future method."
    )
    if not result.facts:
        st.info("No Scope figure, base year, net-zero year or assurance statement was extracted.")
    else:
        fact_df = pd.DataFrame(
            [{"Item": fact.label, "Value": fact.value, "Page": fact.page, "Sentence": fact.sentence} for fact in result.facts]
        )
        st.dataframe(fact_df, width="stretch", hide_index=True)
        st.download_button("Download extracted facts CSV", fact_df.to_csv(index=False).encode(), "ghg_and_assurance.csv", "text/csv")

with tab_reg:
    st.caption(f"Primary sources are on each card. Rules last reviewed {LAST_REVIEWED}. This is a screen, not legal advice.")
    for card in result.regulations:
        bg, fg = STATUS_STYLE[card.status]
        facts = "".join(f"<li>{html.escape(fact)}</li>" for fact in card.key_facts)
        actions = "".join(
            f'<div class="rec-item"><span class="rec-num">{index:02d}</span><span>{html.escape(action)}</span></div>'
            for index, action in enumerate(card.actions, start=1)
        )
        found = ", ".join(card.evidence_found) if card.evidence_found else "No specific terms found"
        quotes = "".join(
            f"<li>p.{hit.page}: {html.escape(hit.sentence)}</li>" for hit in card.evidence_quotes
        )
        sources = " · ".join(f'<a href="{url}" target="_blank">{html.escape(label)}</a>' for label, url in card.sources)
        st.markdown(
            '<div class="panel reg-card">'
            f'<div class="reg-head"><div class="reg-name">{html.escape(card.name)}</div>'
            f'<span class="reg-chip" style="background:{bg}; color:{fg};">{html.escape(card.status)}</span></div>'
            f'<div class="reg-plain">{html.escape(card.plain)}</div>'
            f'<div class="reg-why"><b>Why:</b> {html.escape(card.why)}</div>'
            f'<div class="reg-sub">Specific evidence in the report</div><div class="reg-body">{html.escape(found)}</div>'
            f"{('<ul>' + quotes + '</ul>') if quotes else ''}"
            f'<div class="reg-sub">Suggested next steps</div>{actions}'
            f'<details class="reg-details"><summary>Key facts (as of {LAST_REVIEWED})</summary><ul>{facts}</ul></details>'
            f'<div class="reg-source">Source: {sources}</div></div>',
            unsafe_allow_html=True,
        )
    reg_df = results_to_dataframe(result.regulations)
    st.download_button("Download regulatory check CSV", reg_df.to_csv(index=False).encode(), "regulatory_check.csv", "text/csv")

with tab_text:
    st.caption("First 8,000 characters of the extracted text, in page order.")
    preview = "\n".join(f"--- page {item.number} ---\n{item.text}" for item in pages)
    st.text_area("Extracted text", preview[:8000], height=420, label_visibility="collapsed")

st.markdown(
    '<div class="footer-note">Screening output, not an assurance opinion. '
    "In-session · no API key · word-boundary rules.</div>",
    unsafe_allow_html=True,
)
