# CARSON — CSRD Audit, Reporting Standards & Oversight Navigator

A no-API Streamlit screen for sustainability-report PDFs. It names the regimes the document actually claims, then checks disclosure gaps, environmental claims, GHG figures and regulatory applicability. It runs in the session. It is not an assurance opinion.

Supported jurisdictions:

- **European Union** — CSRD/ESRS, CBAM, Article 40a for non-EU groups, and generic environmental claims read against Directive (EU) 2024/825.
- **United Arab Emirates** — IFRS S1/S2 when the report names them, a requirement-by-requirement IFRS S1/S2 gap screen, ADX and DFM guidance as voluntary, and Federal Decree-Law No. 11 of 2024 (regularisation period extended to 31 May 2027).
- **India** — SEBI BRSR (sections A, B and C, nine NGRBC principles) and BRSR Core attribute coverage, with numbers and page references when the sentence contains them.

Other named frameworks (GRI, GHG Protocol, SASB, CDP, TNFD, SDGs, a legacy TCFD mention) are detected and are not turned into a CSRD score.

## Live app

[ESG Report Analyser](https://esganalyser-vi66mikxysdymj3hyd8aga.streamlit.app/) on Streamlit Community Cloud. The cloud app sleeps when idle. Locally:

```bash
pip install -r requirements.txt
streamlit run app.py
```

```bash
pip install -r requirements-dev.txt
pytest -q
python -m esg_analyser.cli report.pdf
python -m esg_analyser.cli report.pdf --focus India
```

## What changed, on the same four public PDFs

Scores before this branch counted substrings anywhere in the file. `gri` matched inside drug names, `e1` matched `baseline1`, `s1` matched IFRS S1, and `category 11` matched the balance-sheet total `category 110,206`. Every report received a CSRD readiness percentage.

| Report | Before | After |
| --- | --- | --- |
| [Novo Nordisk Annual Report 2024](https://www.novonordisk.com/content/dam/nncorp/global/en/investors/irmaterial/annual_report/2025/novo-nordisk-annual-report-2024.pdf) (152 pages) | 92/100, CSRD readiness **100%**, greenwashing **High** (4 flags, including clinical “best-in-class”), 1 gap because the exact words “board oversight” were absent | Vocabulary **93/100** on **pages 46–99** (the sustainability statement). **CSRD/ESRS claimed**, plus IFRS S1/S2, GRI (the spelled-out name), GHG Protocol, a legacy TCFD mention and CDP. Claim risk **Medium**, **0** generic high-risk claims. **No gaps** — the board-oversight sentence is recognised. Limited assurance extracted. Scope 1 **131 thousand tonnes CO2e** (p.55) and Scope 3 **2,200 thousand tonnes CO2e** (p.55). |
| [Emirates NBD ESG Report 2024](https://cdn.emiratesnbd.com/assets/pdf/esg_report_2024.pdf) (67 pages) | 96/100, CSRD readiness **40%** with **zero** mentions of CSRD or ESRS, greenwashing **High** including the UAE Net Zero 2050 citation | Vocabulary **90/100**. **CSRD is not claimed.** Named regimes: IFRS S1, GRI, GHG Protocol, SDGs, SASB, CDP, TNFD, DFM guidance, and a legacy TCFD mention. The UAE Net Zero 2050 sentence is a national-strategy citation, not a high-risk claim. Four **eco-friendly / environmentally friendly** sentences remain High under Directive (EU) 2024/825. Limited assurance extracted. **No gaps.** |
| [Majid Al Futtaim Sustainability Report 2024](https://www.majidalfuttaim.com/docs/default-source/reports/maf-sus-pages-full_final.pdf) (156 pages) | 96/100, CSRD readiness **60%** built from `baseline1`, `holding1` and IFRS S1. The sentence “we will conduct a double materiality assessment in 2025” closed the DMA gap | Vocabulary **94/100** on the full report. **CSRD is not claimed. IFRS S1 and IFRS S2 are.** Also GRI, GHG Protocol, SDGs, CDP, TNFD and a legacy TCFD mention. The future-tense DMA sentence does not count as a completed assessment, and it is not raised as a CSRD failure because the report does not claim CSRD. Scope 1 **613,161 tCO2e** (p.9). Limited assurance extracted. **No gaps.** Three generic environmental claims remain High. |
| [Reliance Industries BRSR 2024-25](https://www.ril.com/reports/BRSR202425.pdf) (51 pages) | Not supported | **SEBI BRSR detected**, with sections A, B and C and principles P1–P9. BRSR Core attributes **100% mentioned**. Reasonable assurance extracted. Also GRI and SDGs. **CSRD is not claimed.** Vocabulary 67/100. Nine crosswalk rows, labelled as a thematic overlap rather than a SEBI equivalence. |
| [BASF (Konzern-)Nachhaltigkeitserklärung 2024, German](https://bericht.basf.com/2024/de/_assets/downloads/konzern-nachhaltigkeitserklaerung-basf-gb24.pdf) (181 pages) | A German statement previously scored near zero because the matcher only knew English | Language **German, with English ESRS terms**. CSRD/ESRS claimed. Vocabulary 37/100. ESRS E1-1 (transition plan) and E1-8 (Scope 1, 2 and 3) **evidenced** from German wording such as Übergangsplan and Klimawandel. The file does not cite 2023/2772 or 2026/1563, so the version line says the set is not stated. |

## ESRS version, language and crosswalk

Delegated Regulation (EU) 2026/1563 is the revised ESRS. It entered into force on 10 November 2026 and is mandatory for financial years beginning on or after 1 January 2027. A financial year starting in 2026 may use the 2023 set or the revised set, and must say which ([EUR-Lex](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32026R1563)). The ESRS tab reads that citation, lists topics named in a double-materiality sentence, and scores ESRS 2 and E1 datapoints as evidenced, thin, not material, phase-in omitted or not addressed, each with the sentence and the page. XBRL tagging is marked draft. EFRAG's 2026 taxonomy is not a tagging rule, and ESMA has not made tagging mandatory.

Official terms in German, French, Spanish, Italian, Dutch, Swedish and Danish are matched with the same word boundaries as English. German, French and Italian phrases are the titles in the language versions of Delegated Regulation (EU) 2023/2772 on EUR-Lex (Nachhaltigkeitserklärung, doppelte Wesentlichkeit, déclaration relative à la durabilité, double importance, dichiarazione di sostenibilità, doppia rilevanza). A German paragraph that only says “doppelte Wesentlichkeit”, “Klimawandel” and “eigene Belegschaft” is read as a German CSRD statement, not as an empty file.

ISSB screening is a separate mode in the sidebar. It accepts sustainability reports, standalone IFRS S1/S2 reports, integrated annual reports and financial reports, finds the sustainability and climate section in a long file, and scores IFRS S1 general requirements and the four core pillars for both S1 and S2. The same checklist also remains on the IFRS S1/S2 tab of framework analysis. The checklist is `esg_analyser/data/ifrs_s1_s2_checklist.json`. Each row is Disclosed, Partial or Missing, with a page, a quote and a gap note. No evidence is Missing. A bare keyword is Partial at most. Financed emissions are Disclosed only when absolute figures, methodology, a sector or asset-class split, and coverage are present. Contents, index and glossary pages are not evidence. The screen includes a CSV of the full table.

The Crosswalk tab is one row per finding, with columns for ESRS, IFRS S1/S2, GRI and BRSR, and a CSV download. Scope 1, 2 and 3 cite the IFRS Foundation note of 26 June 2025 that GRI 102 and IFRS S2 treat those GHG disclosures as equivalent when they are measured with the GHG Protocol. BRSR rows say the overlap is thematic. SEBI has not stated equivalence.

On the four English-language reports the headline vocabulary scores are unchanged from the previous screen: Novo 93, Emirates NBD 90, Majid Al Futtaim 94, Reliance 67. Novo's E1-1 and E1-8 are evidenced. Emirates NBD and Majid Al Futtaim still have no ESRS datapoint score, because they do not claim CSRD.

A worked reading of Novo Nordisk: the file is an integrated annual report. The screen uses pages 46–99, where the sustainability statement sits, so a clinical “best-in-class” sentence and the financial total `category 110,206` do not drive the result. The statement is CSRD/ESRS, it records limited assurance, and the board sentence (“the board of directors … providing oversight”) is not flagged as missing.

## Regulatory cards

Each card cites a primary text. Rules were reviewed on **11 December 2026**.

- EU CSRD for EU undertakings — [Directive (EU) 2026/470](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32026L0470), [Directive (EU) 2022/2464](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32022L2464), [Delegated Regulation (EU) 2026/1563](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32026R1563). From FY2027 both EUR 450 million net turnover and 1,000 employees. Wave 1 still covers three financial years from 1 January 2024. Transposition of the Omnibus amendments is due 19 March 2027.
- Article 40a — same directives. EUR 450 million EU turnover in each of the last two years, an EU subsidiary above EUR 200 million, and a branch above EUR 200 million only if there is no such subsidiary. First year remains a financial year starting on or after 1 January 2028.
- CBAM — [Regulation (EU) 2023/956](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32023R0956) Article 2a. A blank goods answer is “check further”, not “out of scope”.
- Claims — [Directive (EU) 2024/825](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32024L0825), in application from 27 September 2026.
- UAE climate law — [Federal Decree-Law No. 11 of 2024](https://uaelegislation.gov.ae/en/legislations/2558), in force 30 May 2025. [Cabinet Resolution No. 147 of 2026](https://uaelegislation.gov.ae/en/legislations/4603) extends the Article 18 regularisation period by one year from 31 May 2026, to **31 May 2027**.
- ADX (June 2025) and DFM (2025) guides are voluntary.
- India — [SEBI LODR Master Circular, updated 30 January 2026](https://www.sebi.gov.in/sebi_data/attachdocs/jan-2026/1769776024792.pdf), Section IV-B, incorporating [circular SEBI/HO/CFD/CFD-PoD-1/P/CIR/2025/42](https://www.sebi.gov.in/legal/circulars/mar-2025/measures-to-facilitate-ease-of-doing-business-with-respect-to-framework-for-assurance-or-assessment-esg-disclosures-for-value-chain-and-introduction-of-voluntary-disclosure-on-green-credits_93102.html) of 28 March 2025. BRSR is mandatory for the top 1,000 listed entities from FY2022-23. BRSR Core assessment or assurance: top 150 in FY2023-24, top 250 in FY2024-25, top 500 in FY2025-26, top 1,000 in FY2026-27. Value-chain BRSR Core disclosures are voluntary for the top 250 from FY2025-26 (partners individually at or above 2% of purchases or sales, and disclosure may be capped at 75%). Assessment or assurance of those value-chain disclosures is voluntary from FY2026-27.

## How the rules are organised

`esg_analyser/registry.py` holds the framework list and the gap-check list. Phrases match on word boundaries.

- ESRS 2 and E1 datapoints, the version citation and the material-topic reading are in `esg_analyser/esrs.py`. The CSRD framework's `datapoint_ids` are `ESRS 2` and `ESRS E1`.
- EU-language terms are in `esg_analyser/languages.py` and are attached through `Framework.lexicon`. Arabic is not in this version.
- The crosswalk is `esg_analyser/crosswalk.py`. It reads `Framework.crosswalk_ids` only as a hook; the rows themselves are built from the findings.
- The IFRS S1/S2 checklist is `esg_analyser/data/ifrs_s1_s2_checklist.json`. `esg_analyser/ifrs_gap.py` scores it. IFRS S1 and S2 claims are read by `esg_analyser/ifrs_detect.py`, which does not treat `S1+S2` or `Scope 1+2` as the ISSB standards.

## Limits

Table-heavy pages sometimes split a number from its unit, so a Scope figure can be missed even when the narrative mentions Scope 1. BRSR Core “Disclosed” means the attribute’s sentence also contained a measurement; “Mentioned” means the words were found without one. Vocabulary coverage is not a maturity rating of performance.
