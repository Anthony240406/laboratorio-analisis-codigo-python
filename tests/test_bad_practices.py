"""Pruebas del motor de malas prácticas."""

from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory

from core.file_manager import write_sandbox_sources
from core.models import SourceFile
from modules.bad_practices import analyze_bad_practices

LONG_FUNCTION = "def largo():\n" + "".join(f"    valor_{i} = {i}\n" for i in range(60)) + "    return valor_0\n"

COMPLEX_FUNCTION = """def complejo(valor):
    if valor == 1:
        return 1
    if valor == 2:
        return 2
    if valor == 3:
        return 3
    if valor == 4:
        return 4
    if valor == 5:
        return 5
    if valor == 6:
        return 6
    if valor == 7:
        return 7
    if valor == 8:
        return 8
    if valor == 9:
        return 9
    if valor == 10:
        return 10
    return 0
"""

DUPLICATE_CODE = """def primera(valores):
    total = 0
    positivos = 0
    negativos = 0
    for valor in valores:
        if valor:
            total += valor
    return total


def segunda(elementos):
    total = 0
    positivos = 0
    negativos = 0
    for elemento in elementos:
        if elemento:
            total += elemento
    return total
"""


def analyze_one(code: str):
    """Analiza una sola fuente con umbrales reales del prototipo."""
    with TemporaryDirectory(prefix="pytest_practices_") as temp_dir:
        sources = [SourceFile("main.py", code)]
        sandbox = write_sandbox_sources(sources, Path(temp_dir))
        return analyze_bad_practices(sources, sandbox).findings


def test_long_function_is_reported() -> None:
    findings = analyze_one(LONG_FUNCTION)
    assert any(item.rule_id == "BP001" for item in findings)


def test_high_complexity_is_reported() -> None:
    findings = analyze_one(COMPLEX_FUNCTION)
    assert any(item.rule_id in {"RADON001", "BP004"} for item in findings)


def test_poor_naming_is_reported_but_common_names_are_not() -> None:
    findings = analyze_one("q = 1\nprint(q)\n")
    assert any(item.rule_id == "BP006" for item in findings)
    loop_findings = analyze_one("for i in range(3):\n    print(i)\n")
    assert not any(item.rule_id == "BP006" for item in loop_findings)


DUPLICATE_SUBSTRUCTURE = """def primera(valores):
    total = 0
    positivos = 0
    negativos = 0
    for valor in valores:
        if valor:
            total += valor
    return total


def segunda(elementos):
    inicio = 0
    total = 0
    positivos = 0
    negativos = 0
    for elemento in elementos:
        if elemento:
            total += elemento
    return total
"""


def test_structurally_similar_blocks_are_reported() -> None:
    findings = analyze_one(DUPLICATE_CODE)
    assert any(item.rule_id == "BP007" for item in findings)


def test_structurally_similar_substructures_are_reported() -> None:
    findings = analyze_one(DUPLICATE_SUBSTRUCTURE)
    duplicates = [item for item in findings if item.rule_id == "BP007"]
    assert duplicates
    assert any("5 sentencias" in item.description for item in duplicates)
