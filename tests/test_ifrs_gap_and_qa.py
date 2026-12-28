"""IFRS S1/S2 checklist logic and the QA bugs from the live-app review."""

from esg_analyser.analyse import analyse, analyse_issb
from esg_analyser.claims import find_claims
from esg_analyser.esrs import assess_esrs
from esg_analyser.ghg import extract_facts
from esg_analyser.ifrs_detect import claims_ifrs, looks_like_scope_pair
from esg_analyser.ifrs_gap import assess_ifrs, load_checklist, requirements
from esg_analyser.models import Page
from esg_analyser.textutil import is_navigation_page, issb_span, normalize, readable_quote


def page(text: str, number: int = 1) -> Page:
    return Page(number, text, normalize(text))


def test_checklist_is_reviewable_data_with_paragraph_references():
    data = load_checklist()
    rows = requirements()
    assert data["source"]["ifrs_s1"].startswith("https://www.ifrs.org/")
    assert len(rows) >= 30
    ids = {row["id"] for row in rows}
    assert {"S1-20", "S1-21", "S1-59", "S1-72", "S1-74", "S1-77", "S2-22", "S2-29a1", "S2-29a-financed", "S2-29f", "S2-29g", "S2-33"} <= ids
    pillars = {row["pillar"] for row in rows}
    assert {"General requirements", "Governance", "Strategy", "Risk management", "Metrics and targets"} <= pillars
    assert all(row["paragraph"] for row in rows)


def test_gap_assessment_is_conservative_on_bare_keywords():
    thin = [page("The report mentions scenario analysis and a transition plan.")]
    rows, summary = assess_ifrs(thin)
    by_id = {row["ID"]: row for row in rows}
    assert by_id["S2-22"]["Status"] in {"Partial", "Missing"}
    assert by_id["S2-22"]["Status"] != "Disclosed"
    assert by_id["S2-29a1"]["Status"] == "Missing"
    assert by_id["S1-72"]["Status"] == "Missing"
    assert summary
    assert all(item["Requirements"] == item["Disclosed"] + item["Partial"] + item["Missing"] for item in summary)


def test_section_number_1_5_is_not_climate_scenario_analysis():
    rows, _summary = assess_ifrs([page("1.5 Timing and location of disclosure. The report is published with the annual financial statements.")])
    scenario = next(row for row in rows if row["ID"] == "S2-22")
    assert scenario["Status"] == "Missing"


def test_scope_figure_can_be_disclosed_and_missing_stays_missing():
    rich = [
        page(
            "Scope 1 greenhouse gas emissions were 12,400 tCO2e for the reporting period, "
            "measured under the GHG Protocol using the operational control approach."
        )
    ]
    rows, _summary = assess_ifrs(rich)
    scope1 = next(row for row in rows if row["ID"] == "S2-29a1")
    assert scope1["Status"] == "Disclosed"
    assert scope1["Page"] == "1"
    assert "12,400" in scope1["Quote"] or "Scope 1" in scope1["Quote"]
    scope3 = next(row for row in rows if row["ID"] == "S2-29a3")
    assert scope3["Status"] == "Missing"
    assert scope3["Gap note"]


def test_s1_plus_s2_and_scope_1_plus_2_are_not_ifrs_s1():
    noise = [
        page("Operational emissions cover S1+S2 and Scope 1+2. SASB financed emissions are split by s1, s2 and s3."),
        page("The ISSB published two standards in June 2023."),
    ]
    result = analyse(noise)
    claimed = {item.framework.id for item in result.claimed}
    assert "ifrs_s1" not in claimed
    assert "ifrs_s2" not in claimed
    assert claims_ifrs(noise, "s1") is None
    assert looks_like_scope_pair("Scope 1+2 emissions fell")

    real = [page("This report is prepared in accordance with IFRS S1 and IFRS S2.")]
    claimed = {item.framework.id for item in analyse(real).claimed}
    assert "ifrs_s1" in claimed
    assert "ifrs_s2" in claimed

    punctuated = [page("International Financial Reporting Standards (IFRS) S1 and S2 disclosures.")]
    claimed = {item.framework.id for item in analyse(punctuated).claimed}
    assert "ifrs_s1" in claimed
    assert "ifrs_s2" in claimed


def test_contents_pages_are_not_evidence():
    toc = page(
        "Contents\n"
        "Sustainability statements ................ 57\n"
        "ESRS 2 Basis for preparation ............. 59\n"
        "ESRS 2 Double materiality assessment ..... 67\n"
        "ESRS E1 Climate change ................... 81\n"
        "ESRS E1 Transition plan .................. 88\n"
        "ESRS E1 Gross scope 1, 2, 3 GHG emissions  94\n"
        "GOV-1 Role of the boards ................. 63\n"
        "SBM-1 Strategy, business model ........... 65\n",
        number=57,
    )
    body = page(
        "This CSRD sustainability statement follows ESRS. "
        "The double materiality assessment identified climate change as material. "
        "The transition plan is approved by the board. "
        "Gross Scope 1 emissions were 131 thousand tonnes CO2e.",
        number=80,
    )
    assert is_navigation_page(toc)
    assert not is_navigation_page(body)
    topics, datapoints, _version, _materials = assess_esrs([toc, body], (1, 80), True)
    evidenced = [row for row in datapoints if row["Status"] == "evidenced"]
    assert evidenced
    assert all(row["Page"] != "57" for row in datapoints if row["Page"])
    climate = next(row for row in topics if row["ESRS topic"].startswith("ESRS E1"))
    assert climate["Page"] != "57"


def test_limited_assurance_is_not_read_as_reasonable_from_boilerplate():
    pages = [
        page(
            "Contents\nLimited assurance report ............... 255\nIndependent auditor .................. 250\n"
            "EU taxonomy .......................... 81\nBiodiversity ......................... 103\n",
            number=2,
        ),
        page(
            "Independent Auditor's Limited Assurance Report on the Sustainability Statements. "
            "We have conducted a limited assurance engagement on the Sustainability Statements. "
            "The procedures in a limited assurance engagement vary in nature and timing from, "
            "and are less in extent than for, a reasonable assurance engagement. "
            "Consequently, the level of assurance obtained in a limited assurance engagement is "
            "substantially lower than the assurance that would have been obtained had a reasonable "
            "assurance engagement been performed.",
            number=255,
        ),
        page(
            "The independent auditor's report on the financial statements. "
            "Our objectives are to obtain reasonable assurance about whether the financial statements "
            "are free from material misstatement.",
            number=250,
        ),
    ]
    facts = extract_facts(pages)
    assurance = [fact for fact in facts if fact.kind == "assurance"]
    assert assurance
    assert {fact.value for fact in assurance} == {"limited"}
    assert all(fact.page != 2 for fact in assurance)
    assert any(fact.page == 255 for fact in assurance)


def test_reasonable_assurance_still_reads_the_brsr_field():
    pages = [page("Type of assurance obtained reasonable assurance.")]
    facts = extract_facts(pages)
    assert any(fact.kind == "assurance" and fact.value == "reasonable" for fact in facts)


def test_footnote_digit_is_not_glued_onto_the_quote():
    text = "Market-based method, respectively.\n4\t According to the GHG Protocol, emissions data for direct carbon emissions are reported."
    quote = readable_quote(text, text.lower().find("according"), text.lower().find("according") + 9)
    assert not quote.startswith("4")
    assert quote[0].isupper() or quote.lower().startswith("according")
    assert "GHG Protocol" in quote or "ghg protocol" in quote.lower()
    # Original casing is kept.
    assert "According to the GHG Protocol" in quote or "GHG Protocol" in quote


def test_base_year_is_not_read_from_a_table_header():
    header = page(
        "SBTi and entity-specific climate targets unit scope target value SBTi target value "
        "target year baseline year 2024 baseline value"
    )
    facts = extract_facts([header])
    assert not any(fact.kind == "base_year" and fact.value == "2024" for fact in facts)
    real = page("Progress is measured against a 2019 base year for Scope 1 and Scope 2.")
    facts = extract_facts([real])
    assert any(fact.kind == "base_year" and fact.value == "2019" for fact in facts)


def test_financed_emissions_governance_mention_is_not_disclosed():
    weak = [
        page(
            "The Group ESG Committee reviewed and approved the Group Financed Emissions Framework and Guidelines. "
            "It reviewed transition maturity assessment results for the highest emitting clients, accounting for "
            "95% of financed emissions across eight priority sectors.",
            number=45,
        )
    ]
    row = next(item for item in assess_ifrs(weak)[0] if item["ID"] == "S2-29a-financed")
    assert row["Status"] in {"Partial", "Missing"}
    assert row["Status"] != "Disclosed"
    assert row["Gap note"]


def test_financed_emissions_need_figures_method_split_and_coverage():
    strong = [
        page(
            "Financed emissions were 12,400,000 tCO2e. The methodology follows PCAF. "
            "Absolute financed emissions are split by asset class and by sector, including business loans and project finance. "
            "Coverage is 90% of the lending portfolio.",
            number=18,
        )
    ]
    row = next(item for item in assess_ifrs(strong)[0] if item["ID"] == "S2-29a-financed")
    assert row["Status"] == "Disclosed"
    assert "12,400,000" in row["Quote"] or "PCAF" in row["Quote"] or "Financed emissions" in row["Quote"]


def test_exposure_metric_without_an_amount_stays_partial():
    rows, _summary = assess_ifrs([page("The bank discusses transition risk in its portfolio.")])
    row = next(item for item in rows if item["ID"] == "S2-29b")
    assert row["Status"] == "Partial"


def test_running_contents_header_does_not_hide_a_ghg_table():
    body = page(
        "CONTENTS HIGHLIGHTS SUSTAINABILITY FINANCIAL REVIEW\n"
        "Gross Scope 1 GHG emissions (tCO2eq) 5,769\n"
        "Gross location-based Scope 2 GHG emissions (tCO2eq) 3,139\n"
        "The table reports the Group carbon emissions for the reporting year.",
        number=65,
    )
    assert not is_navigation_page(body)
    rows, _summary = assess_ifrs([body])
    scope1 = next(row for row in rows if row["ID"] == "S2-29a1")
    scope2 = next(row for row in rows if row["ID"] == "S2-29a2")
    assert scope1["Status"] == "Disclosed"
    assert scope2["Status"] == "Disclosed"
    assert scope1["Page"] == "65"


def test_scope_figure_accepts_tco2eq_and_a_unit_before_the_number():
    rows, _summary = assess_ifrs(
        [page("Gross scope 1 GHG emissions (tCO2e) 853. Gross market-based scope 2 GHG emissions (tCO2eq) 3,417.")]
    )
    assert next(row for row in rows if row["ID"] == "S2-29a1")["Status"] == "Disclosed"
    assert next(row for row in rows if row["ID"] == "S2-29a2")["Status"] == "Disclosed"


def test_counterparty_scope_mention_is_not_the_entity_scope_1_total():
    rows, _summary = assess_ifrs(
        [
            page(
                "Our financed emissions are disclosed for counterparties' scope 1, 2 and 3 emissions. "
                "PCAF quality scores cover 12,400 tCO2e of estimated counterparty emissions."
            )
        ]
    )
    scope1 = next(row for row in rows if row["ID"] == "S2-29a1")
    assert scope1["Status"] != "Disclosed"


def test_audit_opinion_is_not_a_sustainability_financial_effect():
    rows, _summary = assess_ifrs(
        [
            page(
                "In our opinion, the consolidated financial statements give a true and fair view of the "
                "Group's assets, liabilities, financial position and cash flows for the year ended 31 December 2024."
            )
        ]
    )
    row = next(item for item in rows if item["ID"] == "S1-34")
    assert row["Status"] != "Disclosed"


def test_issb_span_finds_the_sustainability_section_in_a_long_annual_report():
    pages = [page("Consolidated statement of financial position. Total assets and liabilities.", number=i) for i in range(1, 81)]
    for i in range(40, 56):
        pages[i - 1] = page(
            "Sustainability review. Climate-related risks and financed emissions. Scope 1 and Scope 2 tCO2e. Transition plan.",
            number=i,
        )
    start, end, label = issb_span(pages)
    assert start >= 38
    assert end <= 58
    assert "sustainability" in label
    assert "40" in label or "41" in label
    result = analyse_issb(pages)
    assert result["span"] == (start, end)
    assert result["ifrs_gap"]


def test_desnz_department_name_is_not_a_company_net_zero_target():
    text = (
        "In the UK, we reached a significant milestone in 2024, when the UK Department for "
        "Energy Security & Net Zero (DESNZ) awarded us 3.5 GW of capacity."
    )
    claims = find_claims([page(text)])
    net_zero = [claim for claim in claims if claim.phrase == "net zero"]
    assert net_zero
    assert all(claim.claim_type != "Company target" for claim in net_zero)
    facts = extract_facts([page(text + " The UAE's net zero 2050 initiative is a national strategy.")])
    assert not any(fact.kind == "net_zero_year" for fact in facts)
