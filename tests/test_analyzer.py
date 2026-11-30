"""Prueba de integración del orquestador y ejecución independiente."""

from __future__ import annotations

from core.analyzer import run_analysis
from core.file_manager import source_from_editor

CODE = """import os


def revisar(valor):
    archivo = open('/tmp/demo', 'w')
    return eval(valor)


raise RuntimeError('este código no debe ejecutarse')
"""


def test_all_modules_run_together() -> None:
    sources = source_from_editor(CODE)
    result = run_analysis(sources, ["ai", "errors", "bad_practices"])
    assert result.modules == ["ai", "errors", "bad_practices"]
    assert any(item.module == "errors" for item in result.findings)
    assert result.ai_report is not None
    assert len(result.files) == 1


def test_modules_can_run_independently() -> None:
    sources = source_from_editor(CODE)
    errors = run_analysis(sources, ["errors"])
    practices = run_analysis(sources, ["bad_practices"])
    assert {item.module for item in errors.findings} == {"errors"}
    assert {item.module for item in practices.findings} == {"bad_practices"}
    assert errors.ai_report is None


def test_source_code_is_not_executed() -> None:
    sources = source_from_editor("raise RuntimeError('no ejecutar')\n")
    result = run_analysis(sources, ["errors"])
    assert isinstance(result.findings, list)


def test_progress_reports_each_selected_module() -> None:
    seen: list[str] = []
    sources = source_from_editor(CODE)
    run_analysis(sources, ["ai", "errors"], on_progress=seen.append)
    assert seen == ["ai", "errors"]
