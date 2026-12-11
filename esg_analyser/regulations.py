"""Applicability cards. Every card cites a primary legal text.

Profile keys (all optional, default ``Not sure``):

* ``hq``: Inside the EU | Outside the EU | Not sure
* ``employees_1000``, ``turnover_450``: Yes | No | Not sure  (EU undertaking)
* ``eu_turnover_450``, ``eu_subsidiary_200``, ``eu_branch_200``
* ``exports_to_eu``, ``cbam_goods`` (list), ``cbam_tonnage``
* ``operates_in_uae``
* ``listed_in_india``, ``india_band``: Top 150 | Top 250 | Top 500 | Top 1000 |
  Outside the top 1000 | Not sure
"""

from __future__ import annotations

import pandas as pd

from esg_analyser.models import Hit, Page, RegResult
from esg_analyser.textutil import find_phrase, phrase_re

LAST_REVIEWED = "11 December 2026"

LIKELY = "Likely applies"
MAYBE = "Check further"
UNLIKELY = "Unlikely to apply"
NOT_RELEVANT = "Not this check"
VOLUNTARY = "Voluntary guidance"

YES, NO, NOT_SURE = "Yes", "No", "Not sure"

STATUS_STYLE = {
    LIKELY: ("#FBEAE8", "#B23A2F"),
    MAYBE: ("#FCF3E0", "#9A6A12"),
    UNLIKELY: ("#E7F5EC", "#0C7C43"),
    NOT_RELEVANT: ("#EDF1EE", "#59635C"),
    VOLUNTARY: ("#E7F1FB", "#1D4E89"),
}

CBAM_MASS_GOODS = ["Iron and steel", "Aluminium", "Cement", "Fertilisers"]
CBAM_NO_THRESHOLD_GOODS = ["Hydrogen", "Electricity"]
CBAM_GOODS = CBAM_MASS_GOODS + CBAM_NO_THRESHOLD_GOODS

EURLEX_470 = "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32026L0470"
EURLEX_2464 = "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32022L2464"
EURLEX_1563 = "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32026R1563"
EURLEX_CBAM = "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32023R0956"
EURLEX_825 = "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32024L0825"
SEBI_MASTER = "https://www.sebi.gov.in/sebi_data/attachdocs/jan-2026/1769776024792.pdf"
SEBI_2025_42 = (
    "https://www.sebi.gov.in/legal/circulars/mar-2025/"
    "measures-to-facilitate-ease-of-doing-business-with-respect-to-framework-for-assurance-or-assessment-"
    "esg-disclosures-for-value-chain-and-introduction-of-voluntary-disclosure-on-green-credits_93102.html"
)
ADX_GUIDE = "https://www.adx.ae/-/media/adx/related-documents/sustainability/esg-disclosure-guidance-for-listed-companies-eng.pdf"
DFM_GUIDE = "https://assets.dfm.ae/docs/default-source/dfm-documents/dfm-guide-to-esg-reporting-2025.pdf"

# Specific evidence only. Generic words such as "verified" and "installation" are not evidence.
_EVIDENCE = {
    "cbam": ("cbam", "carbon border adjustment", "embedded emissions"),
    "csrd_eu": ("csrd", "esrs", "sustainability statement"),
    "csrd_non_eu": ("csrd", "esrs", "sustainability statement"),
    "uae_climate_law": ("moccae", "decree-law", "federal decree-law", "uae climate law", "emissions inventory"),
    "adx": ("abu dhabi securities exchange", "adx esg"),
    "dfm": ("dubai financial market", "dfm esg"),
    "brsr": ("brsr", "business responsibility and sustainability", "ngrbc"),
}


def _full_norm(pages: list[Page]) -> str:
    return " ".join(page.norm for page in pages)


def _evidence(pages: list[Page], key: str) -> tuple[list[str], list[Hit]]:
    found: list[str] = []
    quotes: list[Hit] = []
    for phrase in _EVIDENCE.get(key, ()):
        hits = find_phrase(pages, phrase, limit=1)
        if hits:
            found.append(phrase)
            quotes.extend(hits)
    return found, quotes


def _result(key, name, plain, status, why, actions, facts, sources, jurisdiction, pages) -> RegResult:
    found, quotes = _evidence(pages, key)
    return RegResult(key, name, plain, status, why, actions, facts, found, quotes, sources, jurisdiction)


def assess_cbam(profile: dict, pages: list[Page]) -> RegResult:
    exports = profile.get("exports_to_eu", NOT_SURE)
    goods = profile.get("cbam_goods") or []
    tonnage = profile.get("cbam_tonnage", NOT_SURE)
    facts = [
        "The definitive regime started on 1 January 2026. The 2023–2025 phase was reporting only.",
        "Annex I covers cement, electricity, fertilisers, iron and steel, aluminium and hydrogen.",
        "Article 2a exempts an importer whose combined net mass of iron and steel, aluminium, fertilisers and cement stays at or below 50 tonnes in a calendar year. Electricity and hydrogen have no mass exemption.",
        "The legal duty sits on the EU importer (the authorised CBAM declarant). Non-EU producers are asked for installation-level embedded-emissions data.",
    ]
    sources = [
        ("Regulation (EU) 2023/956 (consolidated, Article 2a and Annex VII)", EURLEX_CBAM),
        ("European Commission — CBAM definitive regime", "https://taxation-customs.ec.europa.eu/carbon-border-adjustment-mechanism/cbam-definitive-regime_en"),
    ]
    common = dict(key="cbam", name="EU CBAM", plain="A carbon price on certain goods imported into the EU, so they face a cost comparable to the EU ETS.", facts=facts, sources=sources, jurisdiction="European Union", pages=pages)

    if exports == NO:
        return _result(status=UNLIKELY, why="You said you do not export goods to the EU.", actions=["Re-check if you start selling CBAM goods into the EU."], **common)
    if exports != YES:
        return _result(status=MAYBE, why="Not enough information about exports to the EU.", actions=["Confirm whether you sell iron and steel, aluminium, cement, fertilisers, hydrogen or electricity into the EU."], **common)
    if not goods:
        return _result(
            status=MAYBE,
            why="You export to the EU, and the goods question was left blank. The list contains only CBAM goods, so a blank answer is not evidence that your goods are outside the regulation.",
            actions=["Select the CBAM goods you ship, or confirm that you ship none of them."],
            **common,
        )
    actions = [
        "Expect EU importers to ask for embedded emissions by product and installation.",
        "Actual installation data usually beats the EU default values, which are set conservatively.",
        "Plan for third-party verification where the declarant uses actual emissions.",
    ]
    if any(good in CBAM_NO_THRESHOLD_GOODS for good in goods):
        return _result(status=LIKELY, why="Hydrogen and electricity have no 50-tonne exemption.", actions=actions, **common)
    if tonnage == "More than 50 tonnes a year":
        return _result(
            status=LIKELY,
            why="You ship more than 50 tonnes a year of mass-based CBAM goods. The 50-tonne test is applied per EU importer across all of that importer's suppliers, so this is a strong signal rather than proof that each buyer is in scope.",
            actions=actions,
            **common,
        )
    if tonnage == "Less than 50 tonnes a year":
        return _result(
            status=MAYBE,
            why="Your own volume is under 50 tonnes. The threshold is the importer's combined imports, not one supplier's volume.",
            actions=["Ask each EU buyer whether they are an authorised CBAM declarant."],
            **common,
        )
    return _result(status=MAYBE, why="You export CBAM goods and the annual tonnage is unclear.", actions=["Estimate the net tonnes each EU buyer imports from you."] + actions[:1], **common)


def assess_csrd_eu(profile: dict, pages: list[Page]) -> RegResult:
    hq = profile.get("hq", NOT_SURE)
    employees = profile.get("employees_1000", NOT_SURE)
    turnover = profile.get("turnover_450", NOT_SURE)
    facts = [
        "From financial years starting on or after 1 January 2027, an EU undertaking or group reports only if it exceeds both EUR 450 million net turnover and an average of 1,000 employees (Directive (EU) 2026/470).",
        "Wave 1, the original first cohort, is limited to three financial years from 1 January 2024. An undertaking in that cohort that misses the new thresholds leaves the regime for financial years starting on or after 1 January 2027.",
        "Member States may exempt undertakings under the new thresholds for financial years starting between 1 January 2025 and 31 December 2026. Articles 1 to 3 of Directive (EU) 2026/470 are to be transposed by 19 March 2027, so national law can still differ.",
        "Delegated Regulation (EU) 2026/1563 entered into force on 10 November 2026. It applies to financial years beginning on or after 1 January 2027. For a financial year starting in 2026, the undertaking may apply the previous ESRS or the revised ESRS and must say which.",
        "The obligation to adopt reasonable-assurance standards was removed. The Commission is to adopt a limited-assurance standard by 1 July 2027.",
        "The value-chain cap protects undertakings that do not exceed an average of 1,000 employees. Sector-specific ESRS will not be adopted; the Commission may issue guidance.",
    ]
    sources = [
        ("Directive (EU) 2026/470 (Omnibus I)", EURLEX_470),
        ("Directive (EU) 2022/2464 (original CSRD application dates)", EURLEX_2464),
        ("Delegated Regulation (EU) 2026/1563 (revised ESRS)", EURLEX_1563),
    ]
    common = dict(
        key="csrd_eu",
        name="EU CSRD for EU undertakings",
        plain="Large EU companies and groups publish a sustainability statement in the management report.",
        facts=facts,
        sources=sources,
        jurisdiction="European Union",
        pages=pages,
    )
    if hq == "Outside the EU":
        return _result(status=NOT_RELEVANT, why="This card is for undertakings established in the EU. Non-EU groups are on the Article 40a card.", actions=["Use the Article 40a card for a non-EU parent."], **common)
    if hq != "Inside the EU" and employees == NOT_SURE and turnover == NOT_SURE:
        return _result(status=MAYBE, why="Headquarters are not confirmed as inside the EU.", actions=["Confirm where the reporting undertaking is established, and its employees and net turnover."], **common)
    if employees == YES and turnover == YES:
        return _result(
            status=LIKELY,
            why="Both the employee test and the turnover test are met. That is the scope from FY2027, and a company of this size is also inside the earlier wave-1 population.",
            actions=[
                "For a financial year starting in 2026, choose the 2023 ESRS or the revised ESRS and state the choice (Delegated Regulation (EU) 2026/1563, Article 2).",
                "Plan for limited assurance. The EU limited-assurance standard is due by 1 July 2027.",
            ],
            **common,
        )
    if employees == NO or turnover == NO:
        return _result(
            status=MAYBE,
            why="At least one of the FY2027 thresholds is not met. That does not by itself end a wave-1 reporting duty for FY2024–FY2026, and Member States may still be transposing Directive (EU) 2026/470 (deadline 19 March 2027).",
            actions=["Check the national transposition for the reporting year, and whether the undertaking was in the original wave-1 cohort."],
            **common,
        )
    return _result(status=MAYBE, why="Employee count or EU turnover is not filled in.", actions=["Confirm average employees and net turnover for the reporting year."], **common)


def assess_csrd_non_eu(profile: dict, pages: list[Page]) -> RegResult:
    hq = profile.get("hq", NOT_SURE)
    turnover = profile.get("eu_turnover_450", NOT_SURE)
    subsidiary = profile.get("eu_subsidiary_200", NOT_SURE)
    branch = profile.get("eu_branch_200", NOT_SURE)
    facts = [
        "Directive (EU) 2026/470 raised the Article 40a thresholds. The third-country undertaking needs EU net turnover above EUR 450 million in each of the last two consecutive financial years.",
        "An EU subsidiary is in scope above EUR 200 million net turnover in the preceding financial year. A branch is in scope above EUR 200 million only where the third-country undertaking has no such subsidiary.",
        "Directive (EU) 2022/2464 set the Article 40a report for financial years starting on or after 1 January 2028. Directive (EU) 2026/470 amended the thresholds and did not replace that application date.",
        "The EU subsidiary or branch publishes the third-country report. It does not prepare the group's ESRS statement as if it were the parent.",
    ]
    sources = [
        ("Directive (EU) 2026/470, Article 40a amendments", EURLEX_470),
        ("Directive (EU) 2022/2464, application timetable", EURLEX_2464),
    ]
    common = dict(
        key="csrd_non_eu",
        name="EU CSRD for non-EU groups (Article 40a)",
        plain="A non-EU group with substantial EU turnover publishes a group sustainability report through an EU subsidiary or branch.",
        facts=facts,
        sources=sources,
        jurisdiction="European Union",
        pages=pages,
    )
    value_chain = "EU customers that are in scope may still request data. Undertakings up to an average of 1,000 employees are protected by the value-chain cap."
    if hq == "Inside the EU":
        return _result(status=NOT_RELEVANT, why="Article 40a is the non-EU group rule. An EU parent uses the EU-undertaking card.", actions=["Use the EU CSRD card."], **common)
    if turnover == NO:
        return _result(status=UNLIKELY, why="EU turnover is below EUR 450 million.", actions=[value_chain], **common)
    if turnover == YES and subsidiary == YES:
        return _result(
            status=LIKELY,
            why="EU turnover exceeds EUR 450 million in the test you answered, and an EU subsidiary exceeds EUR 200 million.",
            actions=["The first Article 40a year is a financial year starting on or after 1 January 2028, with publication the following year.", "Confirm the subsidiary's preceding-year turnover, not a two-year average."],
            **common,
        )
    if turnover == YES and subsidiary == NO and branch == YES:
        return _result(
            status=LIKELY,
            why="There is no EU subsidiary above EUR 200 million, and an EU branch is above EUR 200 million. The branch limb applies only in that case.",
            actions=["Confirm the branch's preceding-year turnover and which entity will publish the report."],
            **common,
        )
    if turnover == YES and subsidiary == NO and branch == NO:
        return _result(status=UNLIKELY, why="EU turnover is high, but neither an EU subsidiary nor an EU branch exceeds EUR 200 million.", actions=["Re-check when a subsidiary or branch grows.", value_chain], **common)
    if turnover != YES:
        return _result(status=MAYBE, why="EU turnover for the Article 40a test is not filled in.", actions=["Check EU net turnover for each of the last two financial years."], **common)
    return _result(status=MAYBE, why="The subsidiary and branch tests are not both answered. The branch matters only if no subsidiary exceeds EUR 200 million.", actions=["Separate the largest EU subsidiary from the largest EU branch."], **common)


def assess_uae(profile: dict, pages: list[Page]) -> RegResult:
    uae = profile.get("operates_in_uae", NOT_SURE)
    facts = [
        "Federal Decree-Law No. (11) of 2024 on the Reduction of Climate Change Effects was issued on 28 August 2024 and took effect on 30 May 2025.",
        "Article 3 applies to sources in the State, including free zones. Article 6 requires designated sources to measure emissions, keep an inventory, report, reduce emissions, and retain records for five years.",
        "Article 18 gave existing sources a regularisation period. Cabinet Resolution No. 147 of 2026 (issued 13 August 2026) extends that period by one year with effect from 31 May 2026, so it runs to 31 May 2027.",
        "Which sites are designated sources is set by the Ministry and the competent local authority, not by the fact of having an office in the UAE.",
    ]
    sources = [
        ("Federal Decree-Law No. 11 of 2024", "https://uaelegislation.gov.ae/en/legislations/2558"),
        ("Cabinet Resolution No. 147 of 2026 (extension to 31 May 2027)", "https://uaelegislation.gov.ae/en/legislations/4603"),
    ]
    common = dict(
        key="uae_climate_law",
        name="UAE Climate Law (Federal Decree-Law No. 11 of 2024)",
        plain="Designated sources in the UAE measure, report and reduce greenhouse gas emissions.",
        facts=facts,
        sources=sources,
        jurisdiction="United Arab Emirates",
        pages=pages,
    )
    if uae == NO:
        return _result(status=UNLIKELY, why="You said you have no operations in the UAE.", actions=["Re-check if you open a site in the UAE, including a free zone."], **common)
    if uae == YES:
        return _result(
            status=LIKELY,
            why="You operate in the UAE. Whether a given site is a designated source depends on MOCCAE and the local competent authority.",
            actions=[
                "Confirm which sites the Ministry has designated as sources.",
                "The regularisation period now runs to 31 May 2027 (Cabinet Resolution No. 147 of 2026).",
                "Keep emissions records for five years.",
            ],
            **common,
        )
    return _result(status=MAYBE, why="UAE operations are not confirmed.", actions=["Confirm whether any entity or site is in the UAE, including free zones."], **common)


def assess_adx(profile: dict, pages: list[Page]) -> RegResult:
    uae = profile.get("operates_in_uae", NOT_SURE)
    facts = [
        "The ADX ESG Disclosure Guidance for Listed Companies (June 2025) is voluntary.",
        "It points issuers to IFRS S1 and S2, GRI, and the UN Sustainable Stock Exchanges and World Federation of Exchanges recommendations.",
        "It sits alongside the SCA corporate governance code and UAE national frameworks, including UAE Net Zero 2050.",
    ]
    sources = [("ADX ESG Disclosure Guidance (June 2025)", ADX_GUIDE)]
    common = dict(key="adx", name="ADX ESG disclosure guidance", plain="Voluntary guidance for ADX-listed companies, aligned with IFRS S1/S2 and GRI.", facts=facts, sources=sources, jurisdiction="United Arab Emirates", pages=pages)
    mentioned = bool(find_phrase(pages, "abu dhabi securities exchange", limit=1) or find_phrase(pages, "adx esg", limit=1))
    if mentioned:
        return _result(status=VOLUNTARY, why="The report names ADX. The June 2025 guide is voluntary.", actions=["Map climate and general sustainability disclosures to IFRS S2 and S1, which the guide treats as the reference."], **common)
    if uae == YES:
        return _result(status=VOLUNTARY, why="UAE operations are in the profile. ADX guidance applies only if you are listed on ADX, and then as voluntary guidance.", actions=["If you are ADX-listed, read the June 2025 guide next to IFRS S1 and S2."], **common)
    return _result(status=NOT_RELEVANT, why="Nothing in the profile or the report points at ADX.", actions=["Open this card if you list on the Abu Dhabi Securities Exchange."], **common)


def assess_dfm(profile: dict, pages: list[Page]) -> RegResult:
    uae = profile.get("operates_in_uae", NOT_SURE)
    facts = [
        "The DFM ESG Reporting Guide (2025) is voluntary.",
        "The 2025 update uses double materiality, climate risks and opportunities, and alignment with ISSB standards.",
        "It encourages disclosure against 32 metrics linked to the Sustainable Stock Exchanges initiative and the World Federation of Exchanges.",
    ]
    sources = [("DFM ESG Reporting Guide 2025", DFM_GUIDE)]
    common = dict(key="dfm", name="DFM ESG reporting guide", plain="Voluntary guidance for DFM-listed companies, with double materiality and ISSB alignment.", facts=facts, sources=sources, jurisdiction="United Arab Emirates", pages=pages)
    mentioned = bool(find_phrase(pages, "dubai financial market", limit=1))
    if mentioned:
        return _result(status=VOLUNTARY, why="The report names the Dubai Financial Market. The 2025 guide is voluntary.", actions=["If you follow the guide, keep the 32 metrics and the double-materiality explanation easy to find."], **common)
    if uae == YES:
        return _result(status=VOLUNTARY, why="UAE operations are in the profile. The DFM guide matters if you are listed on DFM.", actions=["Confirm whether the issuer is DFM-listed."], **common)
    return _result(status=NOT_RELEVANT, why="Nothing in the profile or the report points at DFM.", actions=["Open this card if you list on the Dubai Financial Market."], **common)


def _core_band(band: str) -> str:
    """Which FY the band is inside the mandatory Core assessment glide path."""

    order = ["Top 150", "Top 250", "Top 500", "Top 1000"]
    if band not in order:
        return ""
    # As of December 2026 the open reporting cycle for a March year-end is FY2026-27 (top 1000).
    if band == "Top 150":
        return "FY2023-24"
    if band == "Top 250":
        return "FY2024-25"
    if band == "Top 500":
        return "FY2025-26"
    return "FY2026-27"


def assess_brsr(profile: dict, pages: list[Page]) -> RegResult:
    listed = profile.get("listed_in_india", NOT_SURE)
    band = profile.get("india_band", NOT_SURE)
    brsr_doc = bool(find_phrase(pages, "brsr", limit=1) or find_phrase(pages, "business responsibility and sustainability", limit=1))
    facts = [
        "From FY2022-23, the top 1,000 listed entities by market capitalisation must submit a BRSR. Other listed entities may do so voluntarily. The BRR stopped after FY2021-22 (SEBI circular SEBI/HO/CFD/CMD-2/P/CIR/2021/562 of 10 May 2021, as restated in the LODR Master Circular).",
        "From FY2023-24 the top 1,000 use the updated BRSR format. Essential indicators are mandatory. Leadership indicators are voluntary.",
        "BRSR Core is a subset of KPIs under nine ESG attributes. Assessment or assurance is mandatory on this glide path: top 150 in FY2023-24, top 250 in FY2024-25, top 500 in FY2025-26, top 1,000 in FY2026-27. 'Assessment' means a third-party assessment under Industry Standards Forum standards.",
        "Value-chain BRSR Core disclosures are voluntary for the top 250 from FY2025-26. Partners are those individually at or above 2% of purchases or sales. Disclosure may be limited to 75% of purchases and of sales. Assessment or assurance of value-chain disclosures is voluntary from FY2026-27.",
        "For the first value-chain year, prior-year numbers are voluntary. Circular SEBI/HO/CFD/CFD-PoD-1/P/CIR/2025/42 of 28 March 2025 also introduced a voluntary green-credits disclosure.",
        "Industry standards for BRSR Core (circular SEBI/HO/CFD/CFD-PoD-1/P/CIR/2024/177 of 20 December 2024) apply from FY2024-25.",
    ]
    sources = [
        ("SEBI LODR Master Circular, updated 30 January 2026, Section IV-B", SEBI_MASTER),
        ("Circular SEBI/HO/CFD/CFD-PoD-1/P/CIR/2025/42 (28 March 2025)", SEBI_2025_42),
    ]
    common = dict(
        key="brsr",
        name="SEBI BRSR and BRSR Core",
        plain="India's listed-company sustainability report, plus an assured or assessed KPI subset and a voluntary value-chain layer.",
        facts=facts,
        sources=sources,
        jurisdiction="India",
        pages=pages,
    )
    if listed == NO and not brsr_doc:
        return _result(status=UNLIKELY, why="You said the entity is not listed in India, and the PDF is not a BRSR.", actions=["BRSR remains voluntary for listed entities outside the top 1,000, and is not a duty for an unlisted entity."], **common)
    if listed == NO and brsr_doc:
        return _result(status=VOLUNTARY, why="The PDF follows the BRSR format, and you said the entity is not listed in India. Filing is then voluntary.", actions=["If this is a listed issuer, correct the profile. The top 1,000 must file."], **common)
    if band == "Outside the top 1000":
        return _result(status=VOLUNTARY, why="Outside the top 1,000, BRSR is voluntary. BRSR Core assessment is phased only through the top 1,000.", actions=["You can still file a BRSR. Core assessment is not mandatory at this rank."], **common)
    if listed == YES or brsr_doc:
        since = _core_band(band)
        why = "The PDF is a BRSR." if brsr_doc else "You said the entity is listed in India."
        if since:
            why += f" At the rank you selected, mandatory BRSR Core assessment or assurance starts in {since}. For FY2026-27 the duty covers the top 1,000."
        else:
            why += " Confirm the market-capitalisation rank. Mandatory BRSR applies to the top 1,000. Core assessment reaches the top 1,000 in FY2026-27."
        return _result(
            status=LIKELY if listed == YES or brsr_doc else MAYBE,
            why=why,
            actions=[
                "Report essential indicators. Leadership indicators stay voluntary.",
                "For BRSR Core, the board appoints an assessor or assurance provider with no conflict of the kind described in the master circular.",
                "Value-chain KPIs are voluntary for the top 250 from FY2025-26, at the 2% partner threshold, and may be capped at 75% of purchases and of sales.",
            ],
            **common,
        )
    return _result(status=MAYBE, why="Indian listing is not confirmed.", actions=["Confirm whether the entity is listed in India and its market-capitalisation rank."], **common)


def run_regulatory_checks(profile: dict, pages: list[Page], focus: str = "Auto-detect") -> list[RegResult]:
    checks = [
        assess_csrd_eu(profile, pages),
        assess_csrd_non_eu(profile, pages),
        assess_cbam(profile, pages),
        assess_uae(profile, pages),
        assess_adx(profile, pages),
        assess_dfm(profile, pages),
        assess_brsr(profile, pages),
    ]
    order = {
        "European Union": {"csrd_eu": 0, "csrd_non_eu": 1, "cbam": 2},
        "United Arab Emirates": {"uae_climate_law": 0, "adx": 1, "dfm": 2},
        "India": {"brsr": 0},
    }
    rank = order.get(focus, {})
    return sorted(checks, key=lambda item: rank.get(item.key, 50 + checks.index(item)))


def results_to_dataframe(results: list[RegResult]) -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "Regulation": item.name,
                "Status": item.status,
                "Why": item.why,
                "Evidence found in report": ", ".join(item.evidence_found) or "None",
                "Evidence page": ", ".join(str(hit.page) for hit in item.evidence_quotes) or "",
                "Suggested actions": " | ".join(item.actions),
                "Primary source": " | ".join(url for _, url in item.sources),
                "Rules last reviewed": LAST_REVIEWED,
            }
            for item in results
        ]
    )


def text_has(text: str, phrase: str) -> bool:
    return phrase_re(phrase).search(text) is not None
