"""Generación de informes descargables en JSON y CSV."""

from __future__ import annotations

import csv
import io
import json

from core.models import AnalysisResult
from core.result_manager import summarize_findings


def _ai_status(result: AnalysisResult) -> str:
    """Resume el estado del análisis de IA para el informe."""
    if result.ai_report is None:
        return "No ejecutado"
    status = result.ai_report.status
    availability = (
        "modelo disponible" if result.ai_report.model_available else "modelo no disponible"
    )
    return f"{status}; {availability}"


def build_json_report(result: AnalysisResult) -> str:
    """Serializa el informe completo a JSON."""
    payload = result.to_dict()
    payload["summary"] = {
        "files": len(result.files),
        "modules": result.modules,
        "findings": len(result.findings),
        "severities": summarize_findings(result.findings),
    }
    payload["ai_status"] = _ai_status(result)
    payload["recommendations"] = [
        {"rule_id": item.rule_id, "file": item.file, "recommendation": item.recommendation}
        for item in result.findings
        if item.recommendation
    ]
    return json.dumps(payload, ensure_ascii=False, indent=2)


def build_csv_report(result: AnalysisResult) -> str:
    """Serializa el informe completo a CSV con metadatos repetidos por fila."""
    buffer = io.StringIO()
    fieldnames = [
        "generated_at",
        "files",
        "modules",
        "ai_status",
        "total_findings",
        "severity_critical",
        "severity_high",
        "severity_medium",
        "severity_low",
        "severity_info",
        "module",
        "file",
        "line",
        "column",
        "rule_id",
        "source_tool",
        "severity",
        "category",
        "title",
        "description",
        "evidence",
        "recommendation",
        "confidence",
    ]
    writer = csv.DictWriter(buffer, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    counts = summarize_findings(result.findings)
    common = {
        "generated_at": result.generated_at.isoformat(),
        "files": "; ".join(result.files),
        "modules": "; ".join(result.modules),
        "ai_status": _ai_status(result),
        "total_findings": len(result.findings),
        "severity_critical": counts["critical"],
        "severity_high": counts["high"],
        "severity_medium": counts["medium"],
        "severity_low": counts["low"],
        "severity_info": counts["info"],
    }
    if not result.findings:
        writer.writerow(common)
        return buffer.getvalue()
    for item in result.findings:
        row = dict(common)
        row.update(item.to_dict())
        writer.writerow(row)
    return buffer.getvalue()
