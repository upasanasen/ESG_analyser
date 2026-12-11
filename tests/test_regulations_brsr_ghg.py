"""Regulatory cards, BRSR detection and GHG extraction."""

from esg_analyser.analyse import analyse
from esg_analyser.brsr import assess_brsr as screen_brsr
from esg_analyser.ghg import extract_facts
from esg_analyser.models import Page
from esg_analyser.regulations import (
    LIKELY,
    MAYBE,
    UNLIKELY,
    NO,
    YES,
    assess_brsr as brsr_card,
    assess_cbam,
    assess_csrd_non_eu,
    assess_uae,
)
from esg_analyser.textutil import normalize


def page(text: str) -> Page:
    return Page(1, text, normalize(text))


def test_blank_cbam_goods_is_not_treated_as_out_of_scope():
    result = assess_cbam({"exports_to_eu": YES, "cbam_goods": [], "cbam_tonnage": "Not sure"}, [page("annual report")])
    assert result.status == MAYBE
    assert "blank" in result.why.lower()
    assert any("32023R0956" in url for _label, url in result.sources)


def test_article_40a_branch_only_counts_without_a_large_subsidiary():
    base = {"hq": "Outside the EU", "eu_turnover_450": YES}
    branch = assess_csrd_non_eu({**base, "eu_subsidiary_200": NO, "eu_branch_200": YES}, [page("")])
    assert branch.status == LIKELY
    neither = assess_csrd_non_eu({**base, "eu_subsidiary_200": NO, "eu_branch_200": NO}, [page("")])
    assert neither.status == UNLIKELY
    assert any("32026L0470" in url for _label, url in branch.sources)


def test_uae_card_uses_the_extended_regularisation_date_and_ignores_generic_ghg_words():
    pages = [page("Scope 1 and scope 2 greenhouse gas emissions are verified at the installation.")]
    result = assess_uae({"operates_in_uae": YES}, pages)
    assert result.status == LIKELY
    assert "31 May 2027" in " ".join(result.key_facts)
    assert result.evidence_found == []
    assert any("legislations/2558" in url for _label, url in result.sources)
    assert any("legislations/4603" in url for _label, url in result.sources)


def test_brsr_sections_principles_and_a_core_number():
    text = """
    Business Responsibility and Sustainability Report of a listed entity under SEBI LODR.
    Section A: General disclosures. CIN and stock exchange.
    Section B: Management and process disclosures.
    Section C: Principle-wise performance disclosure.
    Principle 1 Principle 2 Principle 3 Principle 4 Principle 5
    Principle 6 Principle 7 Principle 8 Principle 9.
    Scope 1 emissions were 4,200,000 tCO2e. Water consumption was 12000 KL.
    The value chain partners were not assessed this year.
    """
    result = screen_brsr([page(text)])
    assert result.detected
    assert all(result.sections.values())
    assert all(result.principles.values())
    ghg = next(row for row in result.core if row.attribute.startswith("Greenhouse"))
    assert ghg.status == "Disclosed"
    assert ghg.value == "4,200,000"
    assert ghg.page == 1
    assert result.value_chain_mentioned
    assert 0 < result.coverage < 100


def test_brsr_report_is_not_given_a_csrd_readiness_score():
    text = """
    Business Responsibility and Sustainability Report.
    Section A general disclosures. Section B management and process.
    Section C principle-wise performance.
    Principle 6 covers the environment. Scope 1 emissions were 10 tCO2e.
    Scope 2 emissions were 12 tCO2e. Limited assurance on BRSR Core.
    """
    result = analyse([page(text)], focus="India")
    assert result.brsr.detected
    assert "csrd" not in {item.framework.id for item in result.claimed}
    assert result.esrs_topics == []
    assert "CSRD/ESRS is not claimed" not in result.summary or "BRSR" in result.summary
    assert "brsr" in result.summary.lower() or "SEBI" in result.summary


def test_training_agenda_does_not_become_the_assurance_opinion():
    pages = [
        Page(4, "Type of assurance obtained reasonable assurance.", normalize("Type of assurance obtained reasonable assurance.")),
        Page(
            18,
            "ESG familiarisation programme covering the global sustainability landscape and reasonable assurance.",
            normalize(
                "ESG familiarisation programme covering the global sustainability landscape, "
                "business responsibility and sustainability report, reasonable assurance and related updates."
            ),
        ),
    ]
    facts = extract_facts(pages)
    assurance = [fact for fact in facts if fact.kind == "assurance"]
    assert assurance and assurance[0].page == 4
    assert "familiarisation" not in assurance[0].sentence


def test_ghg_extraction_keeps_the_page():
    pages = [page("Scope 1 emissions were 1,234 tCO2e. Limited assurance was provided by the auditor. Our net zero 2045 target stands.")]
    facts = extract_facts(pages)
    scopes = [fact for fact in facts if fact.kind == "scope_1"]
    assert scopes and "1,234" in scopes[0].value and scopes[0].page == 1
    assert any(fact.kind == "assurance" and fact.value == "limited" for fact in facts)
    assert any(fact.kind == "net_zero_year" and fact.value == "2045" for fact in facts)


def test_csrd_report_does_not_inherit_a_brsr_duty():
    pages = [page("Sustainability statement prepared in accordance with the CSRD and ESRS E1.")]
    card = brsr_card({"listed_in_india": NO}, pages)
    assert card.status == UNLIKELY
