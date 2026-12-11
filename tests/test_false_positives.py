"""The false hits from the December 2026 review must stay fixed."""

from esg_analyser.analyse import analyse
from esg_analyser.claims import classify, find_claims, overall_claim_risk
from esg_analyser.models import Page
from esg_analyser.textutil import analysis_span, contains, normalize, phrase_re


def page(text: str, number: int = 1) -> Page:
    return Page(number, text, normalize(text))


def test_gri_ignores_drug_names_and_integrity_and_matches_the_full_name():
    noise = page(
        "The agriculture programme protects soil integrity. CagriSema and cagrilintide "
        "entered phase 3. The grid connection is new."
    )
    result = analyse([noise])
    assert "gri" not in {item.framework.id for item in result.claimed}

    named = page("We report with reference to the Global Reporting Initiative standards.")
    result = analyse([named])
    gri = next(item for item in result.frameworks if item.framework.id == "gri")
    assert gri.claimed
    assert gri.hits[0].page == 1


def test_e1_and_g1_do_not_match_footnote_markers():
    text = "Emissions fell 27.8% from the 2019 baseline1. ISO 14001 covers Majid Al Futtaim Holding1."
    pages = [page(text)]
    assert not contains(pages, "esrs e1")
    assert not contains(pages, "esrs g1")
    assert phrase_re("e1").search(normalize(text)) is None
    assert phrase_re("g1").search(normalize(text)) is None
    real = [page("Disclosures follow ESRS E1 and ESRS G1 in the sustainability statement under the CSRD.")]
    assert contains(real, "esrs e1")
    assert contains(real, "esrs g1")


def test_ifrs_s1_is_not_esrs_s1():
    pages = [page("Preparation has started for the first IFRS S1 and S2 report. Financed emissions are not split by s1, s2 and s3.")]
    result = analyse(pages)
    claimed = {item.framework.id for item in result.claimed}
    assert "ifrs_s1" in claimed
    assert "csrd" not in claimed
    assert not contains(pages, "esrs s1")

    esrs = [page("ESRS S1 Own workforce is included in this CSRD sustainability statement.")]
    assert contains(esrs, "esrs s1")
    assert "csrd" in {item.framework.id for item in analyse(esrs).claimed}


def test_category_11_does_not_match_a_balance_sheet_total():
    text = "Total financial assets at the end of the year by category 110,206."
    assert phrase_re("category 11").search(normalize(text)) is None
    real = "Scope 3 category 11 covers the use of sold products."
    assert phrase_re("category 11").search(normalize(real))


def test_iso_inside_isolation_is_not_evidence_for_a_green_claim():
    assert phrase_re("iso").search(normalize("thermal isolation")) is None
    risk, claim_type, _reason = classify("eco-friendly", "we sell an eco-friendly product with thermal isolation.")
    assert claim_type == "Generic environmental claim"
    assert risk == "High"


def test_uae_net_zero_2050_citation_is_not_a_high_risk_claim():
    sentence = "the group continuously aligns our strategy with the uae net zero 2050 initiative."
    risk, claim_type, _reason = classify("net zero", sentence)
    assert claim_type == "National strategy citation"
    assert risk == "Info"
    claims = find_claims([page(sentence)])
    assert overall_claim_risk(claims) == "Low"


def test_company_net_zero_target_is_not_automatically_high():
    sentence = "we progress towards our net zero 2045 emissions target."
    risk, claim_type, _reason = classify("net zero", sentence)
    assert claim_type == "Company target"
    assert risk == "Medium"


def test_clinical_best_in_class_is_not_an_environmental_claim():
    sentence = (
        "harmonising data from around 1,600 clinical trials has provided best-in-class cardiometabolic data."
    )
    risk, claim_type, _reason = classify("best-in-class", sentence)
    assert claim_type == "Non-environmental use"
    assert risk == "Info"


def test_future_tense_double_materiality_stays_open_and_a_completed_one_closes():
    planned = page(
        "This report is prepared under the CSRD and the ESRS. "
        "In 2025, we will conduct a double materiality assessment to update our key esg topics. "
        "The board of directors provides oversight of sustainability matters."
    )
    gaps = {gap.id: gap for gap in analyse([planned]).gaps}
    assert "double_materiality" in gaps
    assert "planned" in gaps["double_materiality"].title
    assert "board_oversight" not in gaps

    done = page(
        "This CSRD sustainability statement explains the ESRS. "
        "We conducted a double materiality assessment with affected stakeholders. "
        "The board of directors provides oversight of sustainability."
    )
    assert "double_materiality" not in {gap.id for gap in analyse([done]).gaps}


def test_board_oversees_closes_the_gap_without_the_noun():
    text = (
        "Business Responsibility and Sustainability Report. "
        "The board, through established committees, oversees the policy framework for sustainability."
    )
    assert "board_oversight" not in {gap.id for gap in analyse([page(text)]).gaps}


def test_board_oversight_does_not_require_the_exact_bigram():
    text = (
        "Sustainability governance is anchored with the board of directors, which has the "
        "overall responsibility of providing oversight and advice on sustainability matters. "
        "Prepared in accordance with the CSRD."
    )
    assert "board_oversight" not in {gap.id for gap in analyse([page(text)]).gaps}


def test_sustainability_section_is_preferred_inside_a_long_report():
    pages = [page("revenue profit cash flow balance sheet", number=i) for i in range(1, 21)]
    dense = "esrs csrd scope 1 scope 2 double materiality sustainability statement principle 6 " * 2
    pages += [page(dense, number=i) for i in range(21, 31)]
    pages += [page("notes to the consolidated financial statements debit credit", number=i) for i in range(31, 51)]
    start, end, label = analysis_span(pages)
    assert (start, end) == (21, 30)
    assert "sustainability section" in label
