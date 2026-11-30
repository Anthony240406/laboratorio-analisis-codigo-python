"""Envoltorio seguro de Ruff para hallazgos de error y calidad."""

from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
from pathlib import Path

from core.models import Finding, SourceFile

logger = logging.getLogger(__name__)
DEFAULT_TIMEOUT = 30
ERROR_RULES = "E4,E7,E9,F,B"
PRACTICE_RULES = "C4,SIM,PLR,RET,ARG"


def _rule_info(code: str) -> tuple[str, str, str]:
    """Devuelve severidad, categoría y título en español de una regla Ruff."""
    if code.startswith("E9"):
        return "high", "error_sintactico", "Error de sintaxis detectado por Ruff"
    if code == "F821":
        return "high", "error_estatico", "Nombre no definido"
    if code == "F401":
        return "low", "consistencia", "Importación sin uso"
    if code == "F841":
        return "medium", "advertencia_programacion", "Variable asignada sin uso"
    if code.startswith("F"):
        return "medium", "error_estatico", "Problema estático detectado por Ruff"
    if code.startswith("B"):
        return "medium", "advertencia_programacion", "Defecto potencial detectado por Ruff"
    if code.startswith("PLR"):
        return "medium", "mantenibilidad", "Regla de complejidad o estructura incumplida"
    if code.startswith(("SIM", "RET", "C4")):
        return "low", "legibilidad", "Simplificación posible"
    return "low", "consistencia", "Convención de estilo incumplida"


def _recommendation(code: str, message: str) -> str:
    """Traduce una regla en una recomendación concreta."""
    if code == "F821":
        return "Declare el identificador o corrija la referencia."
    if code == "F401":
        return "Elimine la importación o úsela en el módulo."
    if code == "F841":
        return "Elimine la asignación o utilice la variable."
    if code.startswith("E9"):
        return "Corrija la sintaxis en la línea indicada."
    if code.startswith("PLR"):
        return "Reduzca la complejidad o divida la estructura."
    return f"Revise el hallazgo y aplique la corrección sugerida: {message}."


def _evidence(source: SourceFile | None, row: int) -> str:
    """Obtiene la línea de código asociada al hallazgo."""
    if source is None or row < 1:
        return ""
    lines = source.content.splitlines()
    if row > len(lines):
        return ""
    return lines[row - 1].strip()


def run_ruff(
    sources: list[SourceFile],
    sandbox: dict[int, Path],
    rules: str,
    module: str,
    timeout: int = DEFAULT_TIMEOUT,
) -> list[Finding]:
    """Ejecuta Ruff sin shell y convierte su salida JSON en hallazgos."""
    if not sandbox:
        return []
    directory = next(iter(sandbox.values())).parent
    reverse = {path.name: sources[index].path for index, path in sandbox.items() if index < len(sources)}
    by_name = {path.name: sources[index] for index, path in sandbox.items() if index < len(sources)}
    command = [
        sys.executable,
        "-m",
        "ruff",
        "check",
        "--output-format",
        "json",
        "--isolated",
        "--no-cache",
        "--select",
        rules,
        *[path.name for path in sandbox.values()],
    ]
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["PYTHONNOUSERSITE"] = "1"
    try:
        completed = subprocess.run(
            command,
            cwd=str(directory),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env=env,
            check=False,
            shell=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        logger.warning("Ruff no pudo completarse", exc_info=True)
        return []
    if completed.returncode not in (0, 1):
        logger.warning("Ruff devolvió un estado inesperado: %s", completed.stderr[:500])
        return []
    try:
        raw_items = json.loads(completed.stdout or "[]")
    except json.JSONDecodeError:
        logger.warning("Ruff produjo una salida JSON no válida")
        return []

    findings: list[Finding] = []
    for item in raw_items:
        filename = Path(item.get("filename", "")).name
        logical = reverse.get(filename, filename)
        location = item.get("location") or {}
        row = int(location.get("row") or 0)
        column = int(location.get("column") or 0)
        code = str(item.get("code") or "RUFF000")
        message = str(item.get("message") or "Problema detectado por Ruff.")
        severity, category, title = _rule_info(code)
        findings.append(
            Finding(
                module=module,
                file=logical,
                line=row or None,
                column=column or None,
                rule_id=code,
                source_tool="Ruff",
                severity=severity,
                category=category,
                title=title,
                description=message,
                evidence=_evidence(by_name.get(filename), row),
                recommendation=_recommendation(code, message),
                confidence="media",
            )
        )
    return findings
