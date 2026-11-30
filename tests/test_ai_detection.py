"""Pruebas del detector heurístico de indicios de IA."""

from __future__ import annotations

from core.models import SourceFile
from ml.classifier import ClassifierBundle
from ml.feature_extractor import extract_features
from modules import ai_detection
from modules.ai_detection import analyze_ai

DOCUMENTED_CODE = '''"""Módulo de ejemplo para medir características."""

import os


def procesar_datos(datos):
    """Procesa una lista de datos de entrada."""
    resultado = []
    for elemento in datos:
        if elemento:
            resultado.append(elemento)
    return resultado


class Gestor:
    """Gestiona el estado del proceso."""

    def ejecutar(self, datos):
        """Ejecuta la operación principal."""
        return procesar_datos(datos)


print(procesar_datos([1, 2, 3]))
'''

CONTROL_CODE = """def revisar(valor):
    uno = 1
    dos = 2
    tres = 3
    cuatro = 4
    cinco = 5
    seis = 6
    if valor == 1:
        return uno
    if valor == 2:
        return dos
    if valor == 3:
        return tres
    if valor == 4:
        return cuatro
    if valor == 5:
        return cinco
    if valor == 6:
        return seis
    return 0
"""

LONG_DOCSTRINGS_CODE = '''"""Módulo con documentación extensa para medir la longitud media de los docstrings."""

def primero():
    """Realiza la primera operación y devuelve un resultado documentado, extenso y claro."""
    return 1

def segundo():
    """Realiza la segunda operación y devuelve un resultado documentado, extenso y claro."""
    return 2

def tercero():
    """Realiza la tercera operación y devuelve un resultado documentado, extenso y claro."""
    return 3
'''


def test_structural_features_differ_between_files() -> None:
    simple = extract_features("x = 1\n")
    documented = extract_features(DOCUMENTED_CODE)
    assert documented["function_count"] > simple["function_count"]
    assert documented["docstring_ratio"] > simple["docstring_ratio"]
    assert documented["statement_count"] > simple["statement_count"]


def test_no_trained_model_means_no_classification(monkeypatch) -> None:
    monkeypatch.setattr(ai_detection, "load_classifier", lambda: None)
    result = analyze_ai([SourceFile("main.py", DOCUMENTED_CODE)])
    report = result.details["report"]
    assert report.model_available is False
    assert report.classification is None
    assert "No disponible" in report.model_status


def test_model_available_shows_estimate(monkeypatch) -> None:
    bundle = ClassifierBundle(
        pipeline=object(), metadata={"trained_at": "2026-01-01", "labels": []}
    )
    monkeypatch.setattr(ai_detection, "load_classifier", lambda: bundle)
    monkeypatch.setattr(
        ai_detection, "predict", lambda _bundle, _code: "asistido (confianza 70%)"
    )
    result = analyze_ai([SourceFile("main.py", DOCUMENTED_CODE)])
    report = result.details["report"]
    assert report.model_available is True
    assert "asistido" in (report.classification or "")
    assert any(item.rule_id == "ML001" for item in result.findings)


def test_empty_input_is_insufficient() -> None:
    report = analyze_ai([]).details["report"]
    assert report.status == "insuficiente"
    assert report.indicators == ()


def test_unparseable_input_is_insufficient() -> None:
    report = analyze_ai([SourceFile("roto.py", "def f(:\n")]).details["report"]
    assert report.status == "insuficiente"
    assert any(item.rule_id == "AI000" for item in report.indicators)


def test_control_and_docstring_indicators_are_exposed() -> None:
    features = extract_features(CONTROL_CODE)
    assert features["control_count"] >= 6
    assert features["control_per_statement"] > 0
    control_report = analyze_ai([SourceFile("main.py", CONTROL_CODE)]).details["report"]
    assert any(item.rule_id == "AI007" for item in control_report.indicators)
    documented = extract_features(LONG_DOCSTRINGS_CODE)
    assert documented["avg_docstring_length"] >= 80
    doc_report = analyze_ai([SourceFile("main.py", LONG_DOCSTRINGS_CODE)]).details["report"]
    assert any(item.rule_id == "AI008" for item in doc_report.indicators)
