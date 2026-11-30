"""Adaptador de Radon para métricas de complejidad y mantenibilidad."""

from __future__ import annotations

import logging

from radon.complexity import cc_visit
from radon.metrics import h_visit, mi_visit
from radon.raw import analyze as raw_analyze

from core.models import Finding, SourceFile

logger = logging.getLogger(__name__)
COMPLEXITY_WARNING = 10
COMPLEXITY_CRITICAL = 20
MI_WARNING = 65
MI_CRITICAL = 50


def analyze_radon(sources: list[SourceFile]) -> list[Finding]:
    """Genera hallazgos a partir de métricas Radon sin ejecutar el código."""
    findings: list[Finding] = []
    for source in sources:
        try:
            raw = raw_analyze(source.content)
            complexities = cc_visit(source.content)
            maintainability = mi_visit(source.content, multi=True)
            halstead = h_visit(source.content).total
        except (SyntaxError, ValueError, TypeError):
            logger.info("Radon no pudo analizar %s", source.path, exc_info=True)
            continue

        for item in complexities:
            if item.complexity <= COMPLEXITY_WARNING:
                continue
            severity = "high" if item.complexity > COMPLEXITY_CRITICAL else "medium"
            owner = f"{item.classname}.{item.name}" if item.classname else item.name
            findings.append(
                Finding(
                    module="bad_practices",
                    file=source.path,
                    line=item.lineno,
                    column=None,
                    rule_id="RADON001",
                    source_tool="Radon",
                    severity=severity,
                    category="complejidad",
                    title=f"Complejidad ciclomática elevada en {owner}",
                    description=(
                        "La función o método supera el umbral de complejidad definido "
                        f"({COMPLEXITY_WARNING})."
                    ),
                    evidence=(
                        f"CC={item.complexity}; líneas={item.endline - item.lineno + 1}; "
                        f"SLOC={raw.sloc}; volumen Halstead={halstead.volume:.1f}"
                    ),
                    recommendation=(
                        "Divida la función en unidades más pequeñas o reduzca ramas condicionales."
                    ),
                    confidence="alta",
                )
            )

        if raw.sloc > 0 and maintainability < MI_WARNING:
            severity = "medium" if maintainability < MI_CRITICAL else "low"
            findings.append(
                Finding(
                    module="bad_practices",
                    file=source.path,
                    line=None,
                    column=None,
                    rule_id="RADON002",
                    source_tool="Radon",
                    severity=severity,
                    category="mantenibilidad",
                    title="Índice de mantenibilidad bajo",
                    description=(
                        "El índice de mantenibilidad calculado por Radon está por debajo "
                        f"del umbral de {MI_WARNING}."
                    ),
                    evidence=(
                        f"MI={maintainability:.1f}; SLOC={raw.sloc}; "
                        f"comentarios={raw.comments}; volumen Halstead={halstead.volume:.1f}"
                    ),
                    recommendation=(
                        "Reduzca tamaño y complejidad, mejore nombres y documente "
                        "las partes críticas."
                    ),
                    confidence="media",
                )
            )
    return findings
