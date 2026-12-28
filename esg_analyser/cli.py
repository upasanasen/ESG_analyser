"""Score a PDF from the command line. No network and no API key."""

from __future__ import annotations

import json
import sys

from esg_analyser.analyse import analyse
from esg_analyser.pdf import PdfReadError, pages_from_path


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        print("Usage: python -m esg_analyser.cli <report.pdf> [--focus EU|UAE|India] [--issb]", file=sys.stderr)
        return 2
    focus = "Auto-detect"
    issb_mode = "--issb" in args
    if issb_mode:
        args.remove("--issb")
    if "--focus" in args:
        index = args.index("--focus")
        label = args[index + 1]
        focus = {"EU": "European Union", "UAE": "United Arab Emirates", "India": "India"}.get(label, label)
        del args[index : index + 2]
    try:
        pages = pages_from_path(args[0])
    except PdfReadError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    if issb_mode:
        from esg_analyser.analyse import analyse_issb

        print(json.dumps(analyse_issb(pages), indent=2))
        return 0
    result = analyse(pages, focus=focus)
    payload = {
        "file": args[0],
        "pages": result.page_count,
        "span": result.span_label,
        "maturity": result.maturity,
        "grade": result.grade,
        "band": result.band,
        "claim_risk": result.claim_risk,
        "high_claims": sum(1 for claim in result.claims if claim.risk == "High"),
        "gaps": [f"{gap.severity}: {gap.title}" for gap in result.gaps],
        "claimed": [item.framework.name for item in result.claimed],
        "brsr_detected": result.brsr.detected,
        "brsr_core_coverage": result.brsr.coverage,
        "assurance": [fact.value for fact in result.facts if fact.kind == "assurance"],
        "scopes": [f"{fact.label}: {fact.value} (p.{fact.page})" for fact in result.facts if fact.kind.startswith("scope_")],
        "language": result.language,
        "esrs_version": result.esrs_version,
        "material_topics": [f"{row['Topic']}: {row['Reading']}" for row in result.material_topics],
        "datapoints": [
            f"{row['Datapoint']} {row['Status']}"
            for row in result.datapoints
            if row["Status"] != "not addressed"
        ],
        "crosswalk_rows": len(result.crosswalk),
        "ifrs_summary": result.ifrs_summary,
        "ifrs_gap": [
            f"{row['ID']} {row['Status']}"
            for row in result.ifrs_gap
        ],
    }
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
