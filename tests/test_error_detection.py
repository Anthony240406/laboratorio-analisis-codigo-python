"""Pruebas del motor de errores estáticos."""

from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

from core.file_manager import write_sandbox_sources
from core.models import SourceFile
from modules.error_detection import analyze_errors


def analyze_one(code: str):
    """Analiza una sola fuente con herramientas externas reales."""
    with TemporaryDirectory(prefix="pytest_errors_") as temp_dir:
        sources = [SourceFile("main.py", code)]
        sandbox = write_sandbox_sources(sources, Path(temp_dir))
        return analyze_errors(sources, sandbox).findings


def test_undefined_name_is_reported() -> None:
    findings = analyze_one("def calcular():\n    return resultado\n")
    assert any(item.rule_id == "F821" and item.severity == "high" for item in findings)


def test_unused_import_is_reported() -> None:
    findings = analyze_one("import os\n\nx = 1\n")
    assert any(item.rule_id == "F401" for item in findings)


def test_syntax_error_is_reported_with_line() -> None:
    findings = analyze_one("def roto(:\n    pass\n")
    syntax = [item for item in findings if item.rule_id in {"AST001", "E999"}]
    assert syntax
    assert syntax[0].line == 1


def test_dangerous_eval_is_reported_by_bandit() -> None:
    findings = analyze_one("def evaluar(texto):\n    return eval(texto)\n")
    assert any(
        item.rule_id == "B307"
        and item.source_tool == "Bandit"
        and item.severity == "critical"
        for item in findings
    )
