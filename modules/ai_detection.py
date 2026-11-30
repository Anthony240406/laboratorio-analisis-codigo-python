"""Motor de indicios de generación o asistencia por IA."""

from __future__ import annotations

import logging

from core.models import AiIndicator, AiReport, Finding, ModuleResult, SourceFile
from ml.classifier import (
    ClassifierBundle,
    Prediction,
    load_classifier,
    predict,
    predict_details,
)
from ml.feature_extractor import extract_features

logger = logging.getLogger(__name__)

WARNING = (
    "Estos indicadores describen patrones del código, no a su autor. "
    "Un programa humano puede presentarlos y un programa generado por IA puede no hacerlos; "
    "por sí solos no demuestran ni descartan autoría."
)


def _indicators(features: dict[str, float], path: str) -> list[AiIndicator]:
    """Genera indicadores heurísticos a partir de características medidas."""
    items: list[AiIndicator] = []
    if not features.get("parseable", 0.0):
        return [
            AiIndicator(
                rule_id="AI000",
                title="Código no analizable estructuralmente",
                explanation=(
                    "No fue posible construir el AST; solo se aplicaron medidas léxicas básicas."
                ),
                evidence=path,
                value="AST no disponible",
            )
        ]
    if features.get("lines", 0) < 5:
        return []

    if features.get("docstring_ratio", 0) >= 0.8 and features.get("function_count", 0) >= 2:
        items.append(
            AiIndicator(
                rule_id="AI001",
                title="Documentación uniforme de funciones y clases",
                explanation=(
                    "La mayoría de los bloques definidos incluye docstring. Es un patrón "
                    "frecuente en código asistido y también en proyectos humanos disciplinados."
                ),
                evidence=f"docstring_ratio={features['docstring_ratio']}",
                value=f"{features['docstring_ratio']:.0%} de bloques documentados",
            )
        )
    if (
        features.get("avg_line_length", 0) >= 60
        and features.get("line_length_stddev", 99) <= 12
        and features.get("lines", 0) >= 10
    ):
        items.append(
            AiIndicator(
                rule_id="AI002",
                title="Longitud de línea altamente regular",
                explanation=(
                    "Las líneas no vacías tienen longitud similar. Puede reflejar formateo "
                    "automático, una convención de equipo o escritura asistida."
                ),
                evidence=(
                    f"avg_line_length={features['avg_line_length']}, "
                    f"line_length_stddev={features['line_length_stddev']}"
                ),
                value=f"desviación={features['line_length_stddev']}",
            )
        )
    if features.get("snake_case_ratio", 0) >= 0.9 and features.get("identifier_count", 0) >= 10:
        items.append(
            AiIndicator(
                rule_id="AI003",
                title="Nomenclatura consistente en snake_case",
                explanation=(
                    "Los identificadores siguen una convención uniforme. Es una señal débil "
                    "y no implica generación automática."
                ),
                evidence=f"snake_case_ratio={features['snake_case_ratio']}",
                value=f"{features['snake_case_ratio']:.0%} de identificadores",
            )
        )
    if features.get("comment_ratio", 0) >= 0.25:
        items.append(
            AiIndicator(
                rule_id="AI004",
                title="Frecuencia alta de comentarios",
                explanation=(
                    "Una parte notable de las líneas son comentarios. Puede indicar "
                    "explicaciones generadas, documentación cuidada o código docente."
                ),
                evidence=f"comment_ratio={features['comment_ratio']}",
                value=f"{features['comment_ratio']:.0%} de líneas",
            )
        )
    if (
        features.get("token_unique_ratio", 1) <= 0.35
        and features.get("token_count", 0) >= 40
    ):
        items.append(
            AiIndicator(
                rule_id="AI005",
                title="Repetición léxica elevada",
                explanation=(
                    "Pocos tokens diferentes respecto del total. Puede aparecer en plantillas "
                    "repetitivas, código autogenerado o código humano muy estructurado."
                ),
                evidence=f"token_unique_ratio={features['token_unique_ratio']}",
                value=f"unicidad={features['token_unique_ratio']}",
            )
        )
    if features.get("indent_consistency", 0) >= 0.95 and features.get("statement_count", 0) >= 15:
        items.append(
            AiIndicator(
                rule_id="AI006",
                title="Indentación y estructura uniformes",
                explanation=(
                    "La indentación es consistente y el número de instrucciones es alto. "
                    "Esta regularidad puede deberse a formateadores automáticos."
                ),
                evidence=f"indent_consistency={features['indent_consistency']}",
                value=f"consistencia={features['indent_consistency']}",
            )
        )
    if (
        features.get("control_count", 0) >= 6
        and features.get("max_nesting", 99) <= 2
        and features.get("statement_count", 0) >= 20
    ):
        items.append(
            AiIndicator(
                rule_id="AI007",
                title="Estructuras de control numerosas y poco anidadas",
                explanation=(
                    "Hay varias ramas de control distribuidas en una estructura plana. "
                    "Este patrón aparece tanto en plantillas generadas como en código "
                    "humano con validaciones secuenciales."
                ),
                evidence=(
                    f"control_count={features['control_count']}; "
                    f"control_per_statement={features.get('control_per_statement', 0)}"
                ),
                value=f"ramas={features['control_count']}; profundidad={features['max_nesting']}",
            )
        )
    if features.get("avg_docstring_length", 0) >= 80 and features.get("docstring_ratio", 0) >= 0.8:
        items.append(
            AiIndicator(
                rule_id="AI008",
                title="Docstrings extensas y frecuentes",
                explanation=(
                    "Los bloques definidos incluyen docstrings largas de forma casi uniforme. "
                    "Puede reflejar documentación asistida o una convención de equipo "
                    "rigurosa; no identifica a quien escribió el código."
                ),
                evidence=(
                    f"avg_docstring_length={features['avg_docstring_length']}; "
                    f"max_docstring_length={features['max_docstring_length']}"
                ),
                value=f"promedio={features['avg_docstring_length']:.0f} caracteres",
            )
        )
    if (
        features.get("function_count", 0) >= 3
        and features.get("avg_function_length", 0) >= 12
        and features.get("max_function_length", 0)
        <= features.get("avg_function_length", 0) * 1.4 + 2
    ):
        items.append(
            AiIndicator(
                rule_id="AI009",
                title="Longitud de funciones uniforme",
                explanation=(
                    "Las funciones tienen extensiones similares. La regularidad puede venir "
                    "de una plantilla, de formateo automático o de un estilo humano "
                    "consistente."
                ),
                evidence=(
                    f"avg_function_length={features['avg_function_length']}; "
                    f"max_function_length={features['max_function_length']}"
                ),
                value=(
                    f"promedio={features['avg_function_length']:.0f} líneas; "
                    f"máximo={features['max_function_length']}"
                ),
            )
        )
    return items


def _status(
    features: dict[str, float],
    indicators: list[AiIndicator],
    predictions: list[Prediction | None],
) -> str:
    """Combina heurísticas y estimación del modelo sin afirmar autoría."""
    if not features.get("parseable", 0.0) or features.get("lines", 0) < 5:
        heuristic_status = "insuficiente"
    else:
        heuristic_status = "indicios" if len(indicators) >= 2 else "sin_indicios"

    valid = [item for item in predictions if item is not None]
    if not valid:
        return heuristic_status
    ml_ia = any(item.label == "ia" for item in valid)
    ml_humano = any(item.label == "humano" for item in valid)
    if heuristic_status == "indicios" or ml_ia:
        return "indicios"
    if heuristic_status == "sin_indicios" and ml_humano:
        return "sin_indicios"
    return "insuficiente"


def _as_findings(indicators: list[AiIndicator], path: str) -> list[Finding]:
    """Convierte indicadores en hallazgos con severidad informativa."""
    return [
        Finding(
            module="ai",
            file=path,
            line=None,
            column=None,
            rule_id=item.rule_id,
            source_tool="Heurísticas AST/texto",
            severity="info",
            category="indicio_ia",
            title=item.title,
            description=item.explanation,
            evidence=item.evidence,
            recommendation=(
                "Compare con código de procedencia conocida antes de interpretar este patrón."
            ),
            confidence="baja",
        )
        for item in indicators
    ]


def analyze_ai(sources: list[SourceFile]) -> ModuleResult:
    """Analiza indicios de IA de todas las fuentes proporcionadas."""
    if not sources:
        empty = AiReport(
            status="insuficiente",
            indicators=(),
            explanation="No se proporcionó código.",
            warning=WARNING,
            model_status="No evaluado",
            model_available=False,
        )
        return ModuleResult(module="ai", details={"report": empty})

    all_features: list[dict[str, float]] = []
    indicators: list[AiIndicator] = []
    findings: list[Finding] = []
    for source in sources:
        features = extract_features(source.content)
        file_indicators = _indicators(features, source.path)
        all_features.append(features)
        indicators.extend(file_indicators)
        findings.extend(_as_findings(file_indicators, source.path))

    bundle: ClassifierBundle | None = load_classifier()
    classification = None
    ml_predictions: list[Prediction | None] = []
    model_summary = ""
    if bundle is None:
        model_status = "No disponible: no existe un modelo entrenado y validado en models/."
    else:
        threshold = bundle.metadata.get("decision_threshold", 0.5)
        margin = bundle.metadata.get("abstention_margin", 0.1)
        model_status = (
            f"Disponible: {bundle.metadata.get('trained_at', 'fecha desconocida')}. "
            f"Umbral IA {threshold} con abstención ±{margin}. "
            "Estimación binaria; no demuestra autoría."
        )
        parts: list[str] = []
        for source in sources:
            detail: Prediction | None = None
            try:
                detail = predict_details(bundle, source.content)
            except Exception:
                logger.warning(
                    "No se pudo estimar con detalle; se usa la estimación básica",
                    exc_info=True,
                )
            text = detail.text if detail is not None else predict(bundle, source.content)
            ml_predictions.append(detail)
            parts.append(f"{source.path}: {text}")
        classification = "; ".join(parts)
        valid = [item for item in ml_predictions if item is not None]
        ia_count = sum(item.label == "ia" for item in valid)
        humano_count = sum(item.label == "humano" for item in valid)
        abstain_count = sum(item.abstained for item in valid)
        model_summary = (
            f" El modelo estimó {ia_count} archivo(s) como IA, {humano_count} como humano "
            f"y {abstain_count} en zona de abstención."
        )
        findings.append(
            Finding(
                module="ai",
                file=sources[0].path,
                line=None,
                column=None,
                rule_id="ML001",
                source_tool="Clasificador local",
                severity="info",
                category="estimacion_ml",
                title="Estimación del clasificador",
                description=classification,
                evidence=model_status,
                recommendation="Contraste la estimación con evidencia de procedencia.",
                confidence="media" if any(not item.abstained for item in valid) else "baja",
            )
        )

    overall_features: dict[str, float] = {
        key: sum(item.get(key, 0) for item in all_features) / len(all_features)
        for key in all_features[0]
        if isinstance(all_features[0].get(key), (int, float))
    }
    valid_predictions = [item for item in ml_predictions if item is not None]
    explanation = (
        f"Se analizaron {len(sources)} archivo(s) y se observaron "
        f"{len(indicators)} indicador(es) con umbrales configurados."
    )
    if model_summary:
        explanation += model_summary
    if valid_predictions:
        heuristic_ia = len(indicators) >= 2
        model_ia = any(item.label == "ia" for item in valid_predictions)
        if heuristic_ia != model_ia:
            explanation += " Las señales heurísticas y del modelo no coinciden; se conservan ambas."
    report = AiReport(
        status=_status(overall_features, indicators, ml_predictions),
        indicators=tuple(indicators),
        explanation=explanation,
        warning=WARNING,
        model_status=model_status,
        model_available=bundle is not None,
        classification=classification,
        features=tuple(all_features),
    )
    return ModuleResult(module="ai", findings=findings, details={"report": report})
