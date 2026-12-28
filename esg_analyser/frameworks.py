"""Disclosure regimes the screener knows how to name.

Coverage phrases are specific on purpose. Bare ``s1``, ``e1``, ``g1``,
``gri`` inside another word, and ``policy`` are not evidence.
"""

from __future__ import annotations

from esg_analyser.languages import claim_lexicon
from esg_analyser.models import Framework
from esg_analyser.registry import register_framework

EUR_LEX_CSRD = "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32026L0470"
EUR_LEX_ESRS = "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32026R1563"
IFRS_S1 = "https://www.ifrs.org/issued-standards/ifrs-sustainability-standards-navigator/ifrs-s1-general-requirements/"
IFRS_S2 = "https://www.ifrs.org/issued-standards/ifrs-sustainability-standards-navigator/ifrs-s2-climate-related-disclosures/"

register_framework(
    Framework(
        id="csrd",
        name="CSRD / ESRS",
        jurisdiction="European Union",
        binding="binding-if-in-scope",
        description="EU sustainability statement under the CSRD and ESRS.",
        phrases=(
            "csrd",
            "corporate sustainability reporting directive",
            "esrs",
            "european sustainability reporting standards",
        ),
        coverage_phrases=(
            "esrs",
            "csrd",
            "double materiality",
            "impact materiality",
            "financial materiality",
            "sustainability statement",
            "esrs e1",
            "esrs s1",
            "esrs g1",
            "esrs 2",
        ),
        source_label="Directive (EU) 2026/470 and Delegated Regulation (EU) 2026/1563",
        source_url=EUR_LEX_ESRS,
        lexicon=claim_lexicon(),
        crosswalk_ids=("ifrs_s2", "gri"),
        datapoint_ids=("ESRS 2", "ESRS E1"),
    )
)

register_framework(
    Framework(
        id="ifrs_s1",
        name="IFRS S1",
        jurisdiction="Global",
        binding="baseline",
        description="General sustainability-related financial disclosures.",
        phrases=("ifrs s1", "ifrs s 1"),
        coverage_phrases=(
            "ifrs s1",
            "sustainability-related risks and opportunities",
            "sustainability related risks and opportunities",
            "connected information",
        ),
        source_label="IFRS S1 General Requirements",
        source_url=IFRS_S1,
        crosswalk_ids=("ifrs_s2", "gri"),
    )
)

register_framework(
    Framework(
        id="ifrs_s2",
        name="IFRS S2",
        jurisdiction="Global",
        binding="baseline",
        description="Climate-related disclosures. TCFD's structure lives here.",
        phrases=("ifrs s2", "ifrs s 2"),
        coverage_phrases=(
            "ifrs s2",
            "climate-related risks and opportunities",
            "climate related risks and opportunities",
            "scenario analysis",
            "transition plan",
            "scope 1",
            "scope 2",
            "scope 3",
        ),
        source_label="IFRS S2 Climate-related Disclosures",
        source_url=IFRS_S2,
        crosswalk_ids=("csrd", "gri", "tcfd"),
    )
)

register_framework(
    Framework(
        id="gri",
        name="GRI",
        jurisdiction="Global",
        binding="voluntary",
        description="Global Reporting Initiative Standards.",
        phrases=("gri", "global reporting initiative"),
        coverage_phrases=(
            "global reporting initiative",
            "gri",
            "gri content index",
            "content index",
            "material topics",
            "universal standards",
        ),
        source_label="GRI Standards",
        source_url="https://www.globalreporting.org/standards/",
        crosswalk_ids=("csrd", "ifrs_s2"),
    )
)

register_framework(
    Framework(
        id="ghg",
        name="GHG Protocol",
        jurisdiction="Global",
        binding="baseline",
        description="Measurement basis still cited by IFRS S2.",
        phrases=("ghg protocol", "greenhouse gas protocol"),
        coverage_phrases=(
            "ghg protocol",
            "scope 1",
            "scope 2",
            "scope 3",
            "market-based",
            "location-based",
        ),
        source_label="GHG Protocol Corporate Standard",
        source_url="https://ghgprotocol.org/corporate-standard",
        crosswalk_ids=("ifrs_s2", "csrd"),
    )
)

register_framework(
    Framework(
        id="tcfd",
        name="TCFD (legacy mention)",
        jurisdiction="Global",
        binding="legacy",
        description="The TCFD was disbanded in 2023. A mention is historical, not a second climate standard.",
        phrases=("tcfd", "task force on climate-related financial disclosures", "taskforce on climate-related financial disclosures"),
        coverage_phrases=("tcfd", "scenario analysis", "physical risk", "transition risk"),
        source_label="IFRS Foundation — TCFD monitoring transferred 2024",
        source_url="https://www.ifrs.org/sustainability/tcfd/",
        crosswalk_ids=("ifrs_s2",),
    )
)

register_framework(
    Framework(
        id="sdg",
        name="UN SDGs",
        jurisdiction="Global",
        binding="voluntary",
        description="Sustainable Development Goals.",
        phrases=("sustainable development goals", "sdg"),
        coverage_phrases=("sustainable development goals", "sdg", "un global compact"),
        source_label="UN Sustainable Development Goals",
        source_url="https://sdgs.un.org/goals",
    )
)

register_framework(
    Framework(
        id="sasb",
        name="SASB",
        jurisdiction="Global",
        binding="voluntary",
        description="SASB industry standards, now maintained with the IFRS Foundation.",
        phrases=("sasb", "sustainability accounting standards board"),
        coverage_phrases=("sasb", "sasb index"),
        source_label="SASB Standards",
        source_url="https://sasb.ifrs.org/",
        crosswalk_ids=("ifrs_s2",),
    )
)

register_framework(
    Framework(
        id="cdp",
        name="CDP",
        jurisdiction="Global",
        binding="voluntary",
        description="CDP climate, water or forest questionnaire.",
        phrases=("cdp",),
        coverage_phrases=("cdp", "cdp score"),
        source_label="CDP",
        source_url="https://www.cdp.net/",
    )
)

register_framework(
    Framework(
        id="tnfd",
        name="TNFD",
        jurisdiction="Global",
        binding="voluntary",
        description="Taskforce on Nature-related Financial Disclosures.",
        phrases=("tnfd", "taskforce on nature-related financial disclosures"),
        coverage_phrases=("tnfd", "nature-related", "leap"),
        source_label="TNFD recommendations",
        source_url="https://tnfd.global/",
    )
)

register_framework(
    Framework(
        id="adx",
        name="ADX ESG guidance",
        jurisdiction="United Arab Emirates",
        binding="voluntary",
        description="Abu Dhabi Securities Exchange ESG disclosure guidance (June 2025), voluntary.",
        phrases=("abu dhabi securities exchange", "adx esg"),
        coverage_phrases=("abu dhabi securities exchange", "ifrs s1", "ifrs s2"),
        source_label="ADX ESG Disclosure Guidance for Listed Companies (June 2025)",
        source_url="https://www.adx.ae/-/media/adx/related-documents/sustainability/esg-disclosure-guidance-for-listed-companies-eng.pdf",
        crosswalk_ids=("ifrs_s1", "ifrs_s2", "gri"),
    )
)

register_framework(
    Framework(
        id="dfm",
        name="DFM ESG guidance",
        jurisdiction="United Arab Emirates",
        binding="voluntary",
        description="Dubai Financial Market ESG reporting guide (2025), voluntary, double materiality and ISSB alignment.",
        phrases=("dubai financial market", "dfm esg"),
        coverage_phrases=("dubai financial market", "double materiality", "ifrs s2"),
        source_label="DFM ESG Reporting Guide 2025",
        source_url="https://assets.dfm.ae/docs/default-source/dfm-documents/dfm-guide-to-esg-reporting-2025.pdf",
        crosswalk_ids=("ifrs_s1", "ifrs_s2"),
    )
)

register_framework(
    Framework(
        id="brsr",
        name="SEBI BRSR",
        jurisdiction="India",
        binding="binding-if-in-scope",
        description="Business Responsibility and Sustainability Report under SEBI LODR.",
        phrases=(
            "business responsibility and sustainability report",
            "business responsibility and sustainability reporting",
            "brsr",
            "ngrbc",
        ),
        coverage_phrases=(
            "brsr",
            "section a",
            "section b",
            "section c",
            "principle 1",
            "principle 6",
            "brsr core",
        ),
        source_label="SEBI LODR Master Circular, Section IV-B (updated 30 January 2026)",
        source_url="https://www.sebi.gov.in/sebi_data/attachdocs/jan-2026/1769776024792.pdf",
    )
)
