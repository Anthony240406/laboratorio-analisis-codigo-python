"""Extracción de características estructurales y léxicas de código Python."""

from __future__ import annotations

import ast
import re
from typing import Any

_IDENTIFIER_RE = re.compile(r"[A-Za-z_]\w*")
_CONTROL_NODES = (
    ast.If,
    ast.For,
    ast.AsyncFor,
    ast.While,
    ast.Try,
    ast.With,
    ast.AsyncWith,
    ast.Match,
)


def _round(value: float) -> float:
    """Redondea métricas para evitar ruido en la salida."""
    return round(float(value), 3)


def _max_nesting(tree: ast.AST) -> int:
    """Calcula la profundidad máxima de estructuras de control."""
    best = 0

    def visit(node: ast.AST, depth: int) -> None:
        nonlocal best
        current = depth + (1 if isinstance(node, _CONTROL_NODES) else 0)
        best = max(best, current)
        for child in ast.iter_child_nodes(node):
            visit(child, current)

    visit(tree, 0)
    return best


def parse_safely(code: str) -> ast.Module | None:
    """Analiza la sintaxis sin ejecutar ni importar el código."""
    try:
        return ast.parse(code)
    except (SyntaxError, ValueError, RecursionError):
        return None


def extract_features(code: str) -> dict[str, float]:
    """Devuelve características numéricas de una unidad de código."""
    lines = code.splitlines()
    nonblank = [line for line in lines if line.strip()]
    features: dict[str, float] = {
        "lines": len(lines),
        "nonblank_lines": len(nonblank),
        "blank_ratio": _round(1 - len(nonblank) / len(lines)) if lines else 0.0,
    }
    if not nonblank:
        return features

    line_lengths = [len(line) for line in nonblank]
    mean_length = sum(line_lengths) / len(line_lengths)
    variance = sum((length - mean_length) ** 2 for length in line_lengths) / len(line_lengths)
    features["avg_line_length"] = _round(mean_length)
    features["line_length_stddev"] = _round(variance**0.5)

    indent_widths = [
        len(line) - len(line.lstrip(" "))
        for line in nonblank
        if line.startswith(" ") and line.strip()
    ]
    if indent_widths:
        common = max(set(indent_widths), key=indent_widths.count)
        features["indent_consistency"] = _round(
            sum(width % 4 == 0 for width in indent_widths) / len(indent_widths)
        )
        features["common_indent_width"] = common
    else:
        features["indent_consistency"] = 0.0
        features["common_indent_width"] = 0

    features["comment_lines"] = sum(1 for line in lines if line.strip().startswith("#"))
    features["comment_ratio"] = _round(features["comment_lines"] / len(lines))

    tree = parse_safely(code)
    if tree is None:
        features["parseable"] = 0.0
        tokens = _IDENTIFIER_RE.findall(code)
        features["token_count"] = len(tokens)
        features["token_unique_ratio"] = _round(len(set(tokens)) / len(tokens)) if tokens else 0.0
        return features

    features["parseable"] = 1.0
    functions = [
        node for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]
    classes = [node for node in ast.walk(tree) if isinstance(node, ast.ClassDef)]
    features["function_count"] = len(functions)
    features["class_count"] = len(classes)
    lengths = [
        node.end_lineno - node.lineno + 1
        for node in functions
        if node.end_lineno is not None
    ]
    features["avg_function_length"] = _round(sum(lengths) / len(lengths)) if lengths else 0.0
    features["max_function_length"] = max(lengths) if lengths else 0
    features["max_nesting"] = _max_nesting(tree)
    features["statement_count"] = sum(1 for node in ast.walk(tree) if isinstance(node, ast.stmt))
    features["control_count"] = sum(1 for node in ast.walk(tree) if isinstance(node, _CONTROL_NODES))
    features["control_per_statement"] = _round(
        features["control_count"] / features["statement_count"]
        if features["statement_count"]
        else 0.0
    )

    blocks: list[ast.AST] = [*functions, *classes, tree]
    docstrings = [ast.get_docstring(node) for node in blocks]
    documented = [item for item in docstrings if item is not None]
    features["documented_blocks"] = len(documented)
    features["docstring_ratio"] = _round(len(documented) / len(blocks)) if blocks else 0.0
    doc_lengths = [len(item) for item in documented]
    features["avg_docstring_length"] = _round(sum(doc_lengths) / len(doc_lengths)) if doc_lengths else 0.0
    features["max_docstring_length"] = max(doc_lengths) if doc_lengths else 0

    names: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            names.append(node.id)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.append(node.name)
        elif isinstance(node, ast.arg):
            names.append(node.arg)
    features["identifier_count"] = len(names)
    if names:
        features["avg_identifier_length"] = _round(sum(len(name) for name in names) / len(names))
        features["short_identifier_ratio"] = _round(
            sum(len(name) <= 2 for name in names) / len(names)
        )
        features["snake_case_ratio"] = _round(
            sum("_" in name and name.islower() for name in names) / len(names)
        )
    else:
        features["avg_identifier_length"] = 0.0
        features["short_identifier_ratio"] = 0.0
        features["snake_case_ratio"] = 0.0

    tokens = _IDENTIFIER_RE.findall(code)
    features["token_count"] = len(tokens)
    features["token_unique_ratio"] = _round(len(set(tokens)) / len(tokens)) if tokens else 0.0
    return features


def dataset_record(code: str, label: str, project_id: str) -> dict[str, Any]:
    """Construye un registro compatible con el formato del dataset."""
    return {
        "code": code,
        "label": label,
        "project_id": project_id,
        "features": extract_features(code),
    }
