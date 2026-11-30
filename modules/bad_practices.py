"""Motor de malas prácticas basado en AST, Radon y Ruff."""

from __future__ import annotations

import ast
import re
from pathlib import Path

from core.models import Finding, ModuleResult, SourceFile
from services.radon_service import analyze_radon
from services.ruff_service import PRACTICE_RULES, run_ruff

MAX_FUNCTION_LINES = 50
MAX_PARAMETERS = 6
MAX_NESTING = 3
MAX_BRANCHES = 8
MIN_DUPLICATE_STATEMENTS = 5
MAX_DUPLICATE_WINDOWS = 100
ALLOWED_SHORT_NAMES = {"i", "j", "k", "x", "y", "z", "n", "m", "t", "e", "f", "r", "s", "a", "b"}
_CONTROL_NODES = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.With, ast.AsyncWith, ast.Match)


def _nesting(node: ast.AST) -> int:
    """Calcula el anidamiento máximo dentro de una función."""
    best = 0

    def walk(current: ast.AST, depth: int) -> None:
        nonlocal best
        next_depth = depth + (1 if isinstance(current, _CONTROL_NODES) else 0)
        best = max(best, next_depth)
        for child in ast.iter_child_nodes(current):
            walk(child, next_depth)

    for statement in node.body:
        walk(statement, 0)
    return best


def _parents(tree: ast.AST) -> dict[ast.AST, ast.AST]:
    """Construye un mapa de nodos padre para evaluar contexto."""
    result: dict[ast.AST, ast.AST] = {}
    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            result[child] = parent
    return result


def _own_rules(source: SourceFile) -> list[Finding]:
    """Aplica reglas propias de tamaño, nombres y duplicidad estructural."""
    findings: list[Finding] = []
    try:
        tree = ast.parse(source.content, filename=source.path)
    except (SyntaxError, ValueError, RecursionError):
        return findings

    parents = _parents(tree)
    lines = source.content.splitlines()

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            length = (node.end_lineno or node.lineno) - node.lineno + 1
            if length > MAX_FUNCTION_LINES:
                findings.append(
                    Finding(
                        module="bad_practices",
                        file=source.path,
                        line=node.lineno,
                        column=node.col_offset + 1,
                        rule_id="BP001",
                        source_tool="Reglas AST",
                        severity="medium",
                        category="funcion_extensa",
                        title=f"Función extensa: {node.name}",
                        description=(
                            f"La función ocupa {length} líneas y supera el umbral de "
                            f"{MAX_FUNCTION_LINES}."
                        ),
                        evidence=f"def {node.name}(...):  # {length} líneas",
                        recommendation="Divida la función en funciones auxiliares con una responsabilidad cada una.",
                        confidence="alta",
                    )
                )
            parameters = (
                len(node.args.posonlyargs)
                + len(node.args.args)
                + len(node.args.kwonlyargs)
                + (1 if node.args.vararg else 0)
                + (1 if node.args.kwarg else 0)
            )
            if parameters > MAX_PARAMETERS:
                findings.append(
                    Finding(
                        module="bad_practices",
                        file=source.path,
                        line=node.lineno,
                        column=node.col_offset + 1,
                        rule_id="BP002",
                        source_tool="Reglas AST",
                        severity="low",
                        category="interfaz",
                        title=f"Demasiados parámetros en {node.name}",
                        description=(
                            f"La función declara {parameters} parámetros, por encima de "
                            f"{MAX_PARAMETERS}."
                        ),
                        evidence=f"def {node.name}(...):  # {parameters} parámetros",
                        recommendation="Agrupe parámetros relacionados en una estructura o reduzca la interfaz.",
                        confidence="media",
                    )
                )
            depth = _nesting(node)
            if depth > MAX_NESTING:
                findings.append(
                    Finding(
                        module="bad_practices",
                        file=source.path,
                        line=node.lineno,
                        column=node.col_offset + 1,
                        rule_id="BP003",
                        source_tool="Reglas AST",
                        severity="medium",
                        category="anidamiento",
                        title=f"Anidamiento profundo en {node.name}",
                        description=(
                            f"La función alcanza {depth} niveles de control, por encima de {MAX_NESTING}."
                        ),
                        evidence=f"{node.name}: profundidad={depth}",
                        recommendation="Extraiga condiciones a funciones auxiliares o use retornos anticipados.",
                        confidence="media",
                    )
                )
            branches = sum(
                1
                for child in ast.walk(node)
                if isinstance(child, _CONTROL_NODES)
            )
            if branches > MAX_BRANCHES:
                findings.append(
                    Finding(
                        module="bad_practices",
                        file=source.path,
                        line=node.lineno,
                        column=node.col_offset + 1,
                        rule_id="BP004",
                        source_tool="Reglas AST",
                        severity="low",
                        category="responsabilidad",
                        title=f"Múltiples responsabilidades en {node.name}",
                        description=(
                            f"La función contiene {branches} estructuras de control. "
                            "Puede estar concentrando varias responsabilidades."
                        ),
                        evidence=f"{node.name}: estructuras de control={branches}",
                        recommendation="Separe los pasos de la función en operaciones independientes.",
                        confidence="baja",
                    )
                )
            if len(node.name) < 3:
                findings.append(
                    Finding(
                        module="bad_practices",
                        file=source.path,
                        line=node.lineno,
                        column=node.col_offset + 1,
                        rule_id="BP005",
                        source_tool="Reglas AST",
                        severity="low",
                        category="nomenclatura",
                        title=f"Nombre poco descriptivo: {node.name}",
                        description="El nombre de la función o método tiene menos de tres caracteres.",
                        evidence=f"def {node.name}(...):",
                        recommendation="Use un nombre que describa la acción que realiza.",
                        confidence="media",
                    )
                )

        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            parent = parents.get(node)
            contextual = isinstance(parent, (ast.For, ast.AsyncFor, ast.comprehension, ast.arg))
            if (
                len(node.id) == 1
                and node.id not in ALLOWED_SHORT_NAMES
                and not contextual
            ):
                line = lines[node.lineno - 1].strip() if node.lineno <= len(lines) else ""
                findings.append(
                    Finding(
                        module="bad_practices",
                        file=source.path,
                        line=node.lineno,
                        column=node.col_offset + 1,
                        rule_id="BP006",
                        source_tool="Reglas AST",
                        severity="low",
                        category="nomenclatura",
                        title=f"Identificador demasiado corto: {node.id}",
                        description=(
                            "Una variable con un carácter puede dificultar la lectura fuera "
                            "de bucles o comprensiones habituales."
                        ),
                        evidence=line,
                        recommendation="Use un nombre que indique el valor o propósito de la variable.",
                        confidence="baja",
                    )
                )
    return findings


class _Normalizer(ast.NodeTransformer):
    """Sustituye nombres y literales para comparar estructura, no contenido."""

    def visit_Name(self, node: ast.Name) -> ast.AST:
        return ast.Name(id="_ID_", ctx=node.ctx)

    def visit_Constant(self, node: ast.Constant) -> ast.AST:
        return ast.Constant(value="_CONST_")

    def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.AST:
        node.name = "_FUNC_"
        return self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> ast.AST:
        node.name = "_FUNC_"
        return self.generic_visit(node)

    def visit_ClassDef(self, node: ast.ClassDef) -> ast.AST:
        node.name = "_CLASS_"
        return self.generic_visit(node)

    def visit_arg(self, node: ast.arg) -> ast.AST:
        node.arg = "_ARG_"
        return node


def _signature(node: ast.AST) -> str:
    """Devuelve una firma estructural normalizada de un bloque."""
    clone = _Normalizer().visit(ast.parse(ast.unparse(node)))
    return re.sub(r"\s+", " ", ast.dump(clone, include_attributes=False))


def _duplicate_findings(sources: list[SourceFile]) -> list[Finding]:
    """Detecta bloques y subestructuras idénticos con un mínimo de sentencias."""
    seen: dict[str, tuple[str, int, str]] = {}
    reported: set[tuple[str, str]] = set()
    findings: list[Finding] = []
    for source in sources:
        try:
            tree = ast.parse(source.content, filename=source.path)
        except (SyntaxError, ValueError, RecursionError):
            continue
        lines = source.content.splitlines()
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            statement_count = len(node.body)
            if statement_count < MIN_DUPLICATE_STATEMENTS:
                continue
            starts = range(
                0,
                statement_count - MIN_DUPLICATE_STATEMENTS + 1,
                max(1, statement_count // MAX_DUPLICATE_WINDOWS),
            )
            for start in starts:
                statements = node.body[start : start + MIN_DUPLICATE_STATEMENTS]
                block = ast.Module(body=statements, type_ignores=[])
                signature = _signature(block)
                previous = seen.get(signature)
                current_id = f"{source.path}:{node.lineno}:{node.name}"
                if previous is None:
                    seen[signature] = (source.path, statements[0].lineno, node.name)
                    continue
                other_file, other_line, other_name = previous
                previous_id = f"{other_file}:{other_line}:{other_name}"
                if previous_id == current_id:
                    continue
                pair = tuple(sorted((previous_id, current_id)))
                if pair in reported:
                    continue
                reported.add(pair)
                line = statements[0].lineno
                evidence = lines[line - 1].strip() if line <= len(lines) else ""
                findings.append(
                    Finding(
                        module="bad_practices",
                        file=source.path,
                        line=line,
                        column=statements[0].col_offset + 1,
                        rule_id="BP007",
                        source_tool="Normalización AST",
                        severity="low",
                        category="duplicidad",
                        title=f"Estructura repetida: {node.name}",
                        description=(
                            f"Un bloque de {len(statements)} sentencias coincide con "
                            f"{other_name} en {other_file}:{other_line}. "
                            "Se compara estructura, por lo que puede tratarse de un patrón usual."
                        ),
                        evidence=evidence,
                        recommendation=(
                            "Extraiga la lógica común a una función reutilizable si la duplicidad es real."
                        ),
                        confidence="baja",
                    )
                )
    return findings


def analyze_bad_practices(
    sources: list[SourceFile],
    sandbox: dict[int, Path],
) -> ModuleResult:
    """Combina reglas AST, Radon y Ruff para evaluar mantenibilidad."""
    findings: list[Finding] = []
    for source in sources:
        findings.extend(_own_rules(source))
    findings.extend(_duplicate_findings(sources))
    findings.extend(analyze_radon(sources))
    findings.extend(run_ruff(sources, sandbox, PRACTICE_RULES, module="bad_practices"))
    return ModuleResult(module="bad_practices", findings=findings, details={"warnings": []})
