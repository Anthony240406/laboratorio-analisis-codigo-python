"""Motor de errores sintácticos, estáticos y patrones potencialmente inseguros."""

from __future__ import annotations

import ast
from pathlib import Path

from core.models import Finding, ModuleResult, SourceFile
from services.bandit_service import run_bandit
from services.ruff_service import ERROR_RULES, run_ruff


def _syntax_findings(source: SourceFile) -> list[Finding]:
    """Detecta errores de sintaxis mediante ast.parse sin ejecutar el código."""
    try:
        ast.parse(source.content, filename=source.path)
    except SyntaxError as exc:
        indentation = "unexpected indent" in exc.msg.lower() or "indentation" in exc.msg.lower()
        rule = "AST002" if indentation else "AST001"
        title = "Error de indentación" if indentation else "Error de sintaxis"
        return [
            Finding(
                module="errors",
                file=source.path,
                line=exc.lineno,
                column=exc.offset,
                rule_id=rule,
                source_tool="AST",
                severity="high",
                category="error_sintactico",
                title=title,
                description=exc.msg,
                evidence=(exc.text or "").strip(),
                recommendation="Corrija la estructura del código en la línea indicada.",
                confidence="alta",
            )
        ]
    except (ValueError, RecursionError):
        return [
            Finding(
                module="errors",
                file=source.path,
                line=None,
                column=None,
                rule_id="AST003",
                source_tool="AST",
                severity="medium",
                category="error_sintactico",
                title="No se pudo construir el árbol sintáctico",
                description="El contenido no pudo representarse como AST.",
                evidence="",
                recommendation="Revise caracteres especiales o anidamiento excesivo.",
                confidence="media",
            )
        ]
    return []


def analyze_errors(
    sources: list[SourceFile],
    sandbox: dict[int, Path],
) -> ModuleResult:
    """Ejecuta AST, Ruff y Bandit sobre las fuentes validadas."""
    findings: list[Finding] = []
    for source in sources:
        findings.extend(_syntax_findings(source))
    findings.extend(run_ruff(sources, sandbox, ERROR_RULES, module="errors"))
    findings.extend(run_bandit(sources, sandbox))
    return ModuleResult(module="errors", findings=findings, details={"warnings": []})
