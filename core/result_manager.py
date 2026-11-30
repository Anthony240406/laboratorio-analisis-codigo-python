"""Consolidación, deduplicación y filtrado de hallazgos."""

from __future__ import annotations

from collections import Counter

from core.models import Finding

SEVERITY_ORDER = {"info": 0, "low": 1, "medium": 2, "high": 3, "critical": 4}


def _dedup_key(finding: Finding) -> tuple[str, str, int | None, str]:
    """Construye la clave de deduplicación de un hallazgo."""
    return (
        finding.module,
        finding.file,
        finding.line,
        " ".join(finding.title.lower().split()),
    )


def _merge_pair(first: Finding, second: Finding) -> Finding:
    """Conserva una sola fuente múltiple para hallazgos equivalentes."""
    sources = []
    for source in (first.source_tool, second.source_tool):
        for part in source.split(" + "):
            if part and part not in sources:
                sources.append(part)
    severity = max(
        (first.severity, second.severity),
        key=lambda item: SEVERITY_ORDER.get(item, 0),
    )
    descriptions = []
    for description in (first.description, second.description):
        if description and description not in descriptions:
            descriptions.append(description)
    recommendations = []
    for recommendation in (first.recommendation, second.recommendation):
        if recommendation and recommendation not in recommendations:
            recommendations.append(recommendation)
    return Finding(
        module=first.module,
        file=first.file,
        line=first.line or second.line,
        column=first.column or second.column,
        rule_id=first.rule_id,
        source_tool=" + ".join(sources),
        severity=severity,
        category=first.category,
        title=first.title,
        description=" | ".join(descriptions),
        evidence=first.evidence or second.evidence,
        recommendation=" | ".join(recommendations),
        confidence=first.confidence,
    )


def consolidate_findings(findings: list[Finding]) -> list[Finding]:
    """Elimina duplicados conservando todas las herramientas que coincidieron."""
    consolidated: dict[tuple[str, str, int | None, str], Finding] = {}
    for finding in findings:
        key = _dedup_key(finding)
        if key in consolidated:
            consolidated[key] = _merge_pair(consolidated[key], finding)
        else:
            consolidated[key] = finding
    return sorted(
        consolidated.values(),
        key=lambda item: (
            -SEVERITY_ORDER.get(item.severity, 0),
            item.file,
            item.line or 0,
            item.title,
        ),
    )


def filter_findings(
    findings: list[Finding],
    module: str | None = None,
    file: str | None = None,
    severity: str | None = None,
    category: str | None = None,
) -> list[Finding]:
    """Filtra hallazgos por cualquier combinación de criterios."""
    return [
        finding
        for finding in findings
        if (module is None or finding.module == module)
        and (file is None or finding.file == file)
        and (severity is None or finding.severity == severity)
        and (category is None or finding.category == category)
    ]


def summarize_findings(findings: list[Finding]) -> dict[str, int]:
    """Cuenta hallazgos por severidad."""
    counts = Counter(finding.severity for finding in findings)
    return {severity: counts.get(severity, 0) for severity in SEVERITY_ORDER}
