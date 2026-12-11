"""Rule-based sustainability-report screening.

The registries in :mod:`esg_analyser.registry` are the extension points for
work that is intentionally not in this version:

* ESG-5 — ESRS datapoint maps register extra gap or topic checks.
* ESG-8 — language lexicons add phrases on :class:`Framework` without
  changing the matcher.
* ESG-10 — crosswalks read ``Framework.crosswalk_ids``.
"""

__version__ = "0.2.0"
