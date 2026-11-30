"""Contratos de datos compartidos por el prototipo."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class SourceFile:
    """Archivo de código validado, identificado por su ruta lógica."""

    path: str
    content: str


@dataclass(frozen=True)
class Finding:
    """Hallazgo estático con procedencia y recomendación."""

    module: str
    file: str
    line: int | None
    column: int | None
    rule_id: str
    source_tool: str
    severity: str
    category: str
    title: str
    description: str
    evidence: str
    recommendation: str
    confidence: str = "media"

    def to_dict(self) -> dict[str, Any]:
        """Devuelve el hallazgo como diccionario serializable."""
        return asdict(self)


@dataclass(frozen=True)
class AiIndicator:
    """Patrón observado por el análisis heurístico de IA."""

    rule_id: str
    title: str
    explanation: str
    evidence: str
    value: str


@dataclass(frozen=True)
class AiReport:
    """Resultado del motor de detección de indicios de IA."""

    status: str
    indicators: tuple[AiIndicator, ...]
    explanation: str
    warning: str
    model_status: str
    model_available: bool
    classification: str | None = None
    features: tuple[dict[str, Any], ...] = ()

    def to_dict(self) -> dict[str, Any]:
        """Devuelve el informe de IA como diccionario serializable."""
        data = asdict(self)
        data["indicators"] = [asdict(item) for item in self.indicators]
        return data


@dataclass
class ModuleResult:
    """Resultado homogéneo devuelto por cada motor de análisis."""

    module: str
    findings: list[Finding] = field(default_factory=list)
    details: dict[str, Any] = field(default_factory=dict)


@dataclass
class AnalysisResult:
    """Resultado consolidado de una ejecución completa."""

    generated_at: datetime
    files: list[str]
    modules: list[str]
    findings: list[Finding]
    ai_report: AiReport | None = None
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Devuelve el resultado completo como diccionario serializable."""
        return {
            "generated_at": self.generated_at.isoformat(),
            "files": list(self.files),
            "modules": list(self.modules),
            "ai": self.ai_report.to_dict() if self.ai_report else None,
            "warnings": list(self.warnings),
            "findings": [item.to_dict() for item in self.findings],
        }
