"""Envoltorio seguro de Bandit para patrones potencialmente inseguros."""

from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
from pathlib import Path

from core.models import Finding, SourceFile

logger = logging.getLogger(__name__)
DEFAULT_TIMEOUT = 40

_TITLES = {
    "B101": "Uso de assert en código no de prueba",
    "B102": "Uso de exec()",
    "B103": "Permisos de archivo demasiado amplios",
    "B301": "Deserialización con pickle",
    "B303": "Uso de hash MD5",
    "B307": "Uso de eval()",
    "B310": "Uso de urllib sin validación",
    "B311": "Uso de generador aleatorio no criptográfico",
    "B506": "Uso inseguro de yaml.load",
    "B602": "Ejecución de procesos con shell=True",
    "B608": "Construcción de consultas SQL dinámicas",
}

_CRITICAL_RULES = {"B102", "B301", "B307", "B506", "B602"}

_RECOMMENDATIONS = {
    "B101": "Use comprobaciones explícitas fuera de las pruebas.",
    "B102": "Evite exec() y valide cualquier entrada antes de procesarla.",
    "B103": "Restrinja los permisos al mínimo necesario.",
    "B301": "Evite deserializar datos no confiables con pickle.",
    "B303": "Use un algoritmo de hash seguro, como SHA-256.",
    "B307": "Evite eval(); analice la entrada con una gramática controlada.",
    "B310": "Valide la URL y use una biblioteca con políticas de seguridad.",
    "B311": "Use secrets para valores criptográficos.",
    "B506": "Use yaml.safe_load.",
    "B602": "Elimine shell=True y pase una lista de argumentos.",
    "B608": "Use consultas parametrizadas.",
}


def _severity(rule: str, value: str) -> str:
    """Convierte la severidad de Bandit a la escala del prototipo."""
    if rule in _CRITICAL_RULES:
        return "critical"
    mapping = {"HIGH": "high", "MEDIUM": "medium", "LOW": "low"}
    return mapping.get(value.upper(), "info")


def run_bandit(
    sources: list[SourceFile],
    sandbox: dict[int, Path],
    timeout: int = DEFAULT_TIMEOUT,
) -> list[Finding]:
    """Ejecuta Bandit sin shell y convierte sus resultados en hallazgos."""
    if not sandbox:
        return []
    directory = next(iter(sandbox.values())).parent
    config = directory / "bandit_empty.yaml"
    config.write_text("{}\n", encoding="utf-8")
    reverse = {path.name: sources[index].path for index, path in sandbox.items() if index < len(sources)}
    command = [
        sys.executable,
        "-m",
        "bandit",
        "-q",
        "-f",
        "json",
        "-c",
        config.name,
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
        logger.warning("Bandit no pudo completarse", exc_info=True)
        return []
    try:
        payload = json.loads(completed.stdout or "{}")
    except json.JSONDecodeError:
        logger.warning("Bandit produjo una salida JSON no válida: %s", completed.stderr[:300])
        return []
    findings: list[Finding] = []
    for item in payload.get("results", []):
        filename = Path(item.get("filename", "")).name
        rule = str(item.get("test_id") or "B000")
        message = str(item.get("issue_text") or "Patrón potencialmente inseguro.")
        findings.append(
            Finding(
                module="errors",
                file=reverse.get(filename, filename),
                line=int(item.get("line_number") or 0) or None,
                column=int(item.get("col_offset") or 0) or None,
                rule_id=rule,
                source_tool="Bandit",
                severity=_severity(rule, str(item.get("issue_severity") or "LOW")),
                category="vulnerabilidad_potencial",
                title=_TITLES.get(rule, f"Patrón inseguro {rule}"),
                description=message,
                evidence=str(item.get("code") or "").strip(),
                recommendation=_RECOMMENDATIONS.get(
                    rule, "Revise el patrón y aplique una alternativa segura."
                ),
                confidence="media",
            )
        )
    return findings
