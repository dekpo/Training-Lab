from __future__ import annotations

from .schema import Scenario


def score(sc: Scenario) -> float:
    """0..1: mostly verification evidence, partly completeness."""
    checks = sc.validation.checks
    if not checks or any(c.outcome == "fail" and c.name != "independent_tests" for c in checks):
        return 0.0
    verified = sum(c.outcome == "pass" for c in checks) / len(checks)
    richness = sum(min(len(items) / wanted, 1) for items, wanted in (
        (sc.functional_requirements, 4), (sc.edge_cases, 4), (sc.common_mistakes, 3), (sc.evaluation_criteria, 3))) / 4
    detail = min((len(sc.description) + len(sc.context)) / 800, 1)
    return round(0.6 * verified + 0.25 * richness + 0.15 * detail, 3)
