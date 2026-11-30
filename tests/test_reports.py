"""Pruebas de consolidación, filtrado y generación de informes."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from core.models import AiReport, AnalysisResult, Finding
from core.result_manager import (
    consolidate_findings,
    filter_findings,
    summarize_findings,
)
from services.report_service import build_csv_report, build_json_report


def finding(rule: str, tool: str, severity: str = "medium") -> Finding:
    """Crea un hallazgo de prueba con datos completos."""
    return Finding(
        module="errors",
        file="main.py",
        line=7,
        column=4,
        rule_id=rule,
        source_tool=tool,
        severity=severity,
        category="error_estatico",
        title="Nombre no definido",
        description="Se encontró una referencia no definida.",
        evidence="print(resultado)",
        recommendation="Declare el identificador.",
    )


def result_with(findings: list[Finding]) -> AnalysisResult:
    """Construye un resultado válido para probar informes."""
    report = AiReport(
        status="indicios",
        indicators=(),
        explanation="Prueba",
        warning="No demuestra autoría.",
        model_status="No disponible",
        model_available=False,
    )
    return AnalysisResult(
        generated_at=datetime(2026, 11, 29, 12, 0, tzinfo=UTC),
        files=["main.py"],
        modules=["errors"],
        findings=findings,
        ai_report=report,
    )


def test_duplicates_are_merged_keeping_both_sources() -> None:
    merged = consolidate_findings([finding("F821", "Ruff"), finding("F821", "Bandit")])
    assert len(merged) == 1
    assert "Ruff" in merged[0].source_tool
    assert "Bandit" in merged[0].source_tool


def test_filters_combine_all_criteria() -> None:
    items = [finding("F821", "Ruff"), finding("F401", "Ruff", "low")]
    assert len(filter_findings(items, severity="low")) == 1
    assert len(filter_findings(items, file="otro.py")) == 0
    assert len(filter_findings(items, category="error_estatico")) == 2


def test_severity_summary_counts_all_levels() -> None:
    counts = summarize_findings([finding("F821", "Ruff", "high")])
    assert counts["high"] == 1
    assert counts["info"] == 0


def test_json_report_contains_metadata_and_recommendations() -> None:
    payload = json.loads(build_json_report(result_with([finding("F821", "Ruff")])))
    assert payload["generated_at"].startswith("2026-11-29")
    assert payload["files"] == ["main.py"]
    assert payload["modules"] == ["errors"]
    assert payload["summary"]["findings"] == 1
    assert payload["ai_status"] == "indicios; modelo no disponible"
    assert payload["recommendations"][0]["recommendation"] == "Declare el identificador."


def test_csv_report_contains_finding_columns() -> None:
    csv_text = build_csv_report(result_with([finding("F821", "Ruff")]))
    assert "rule_id" in csv_text.splitlines()[0]
    assert "Declare el identificador." in csv_text
    assert "main.py" in csv_text
