"""Orquestación de los motores de análisis estático."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from core.file_manager import InputValidationError, write_sandbox_sources
from core.models import AiReport, AnalysisResult, Finding, ModuleResult, SourceFile
from core.result_manager import consolidate_findings
from modules.ai_detection import analyze_ai
from modules.bad_practices import analyze_bad_practices
from modules.error_detection import analyze_errors

SUPPORTED_MODULES = ("ai", "errors", "bad_practices")


def run_analysis(
    sources: list[SourceFile],
    modules: list[str],
    on_progress: Callable[[str], None] | None = None,
) -> AnalysisResult:
    """Ejecuta los módulos seleccionados y devuelve un resultado consolidado."""
    if not sources:
        raise InputValidationError("No hay código válido para analizar.")
    if not modules:
        raise InputValidationError("Seleccione al menos una funcionalidad.")
    unknown = [module for module in modules if module not in SUPPORTED_MODULES]
    if unknown:
        raise InputValidationError(f"Módulos no reconocidos: {', '.join(unknown)}.")

    results: list[ModuleResult] = []
    with TemporaryDirectory(prefix="code_audit_") as temp_dir:
        mapping = write_sandbox_sources(sources, Path(temp_dir))
        for module in SUPPORTED_MODULES:
            if module not in modules:
                continue
            if on_progress is not None:
                on_progress(module)
            if module == "ai":
                results.append(analyze_ai(sources))
            elif module == "errors":
                results.append(analyze_errors(sources, mapping))
            else:
                results.append(analyze_bad_practices(sources, mapping))

    findings: list[Finding] = []
    for result in results:
        findings.extend(result.findings)
    ai_result = next((item for item in results if item.module == "ai"), None)
    ai_report = ai_result.details.get("report") if ai_result else None
    warnings = [str(item) for result in results for item in result.details.get("warnings", [])]
    return AnalysisResult(
        generated_at=datetime.now(UTC),
        files=[item.path for item in sources],
        modules=[module for module in SUPPORTED_MODULES if module in modules],
        findings=consolidate_findings(findings),
        ai_report=ai_report if isinstance(ai_report, AiReport) else None,
        warnings=warnings,
    )
