"""Motor de indicios de generación o asistencia por IA."""

from __future__ import annotations

from core.models import AiIndicator, AiReport, Finding, ModuleResult, SourceFile
from ml.classifier import ClassifierBundle, load_classifier, predict
from ml.feature_extractor import extract_features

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


def _status(features: dict[str, float], indicators: list[AiIndicator]) -> str:
    """Clasifica la suficiencia de la observación heurística."""
    if not features.get("parseable", 0.0) or features.get("lines", 0) < 5:
        return "insuficiente"
    return "indicios" if len(indicators) >= 2 else "sin_indicios"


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
    if bundle is None:
        model_status = "No disponible: no existe un modelo entrenado y validado en models/."
    else:
        model_status = (
            f"Disponible: {bundle.metadata.get('trained_at', 'fecha desconocida')}. "
            "La estimación no demuestra autoría."
        )
        predictions = [predict(bundle, source.content) for source in sources]
        classification = "; ".join(
            f"{source.path}: {value}" for source, value in zip(sources, predictions)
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
                confidence="media",
            )
        )

    overall_features: dict[str, float] = {
        key: sum(item.get(key, 0) for item in all_features) / len(all_features)
        for key in all_features[0]
        if isinstance(all_features[0].get(key), (int, float))
    }
    report = AiReport(
        status=_status(overall_features, indicators),
        indicators=tuple(indicators),
        explanation=(
            f"Se analizaron {len(sources)} archivo(s) y se observaron "
            f"{len(indicators)} indicador(es) con umbrales configurados."
        ),
        warning=WARNING,
        model_status=model_status,
        model_available=bundle is not None,
        classification=classification,
        features=tuple(all_features),
    )
    return ModuleResult(module="ai", findings=findings, details={"report": report})
