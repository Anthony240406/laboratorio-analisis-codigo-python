"""Lectura, validación y preparación segura de entradas de código."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any

from core.models import SourceFile

MAX_FILE_BYTES = 256 * 1024
MAX_TOTAL_BYTES = 4 * 1024 * 1024
MAX_FILES = 100
MAX_ZIP_ENTRIES = 500
MAX_COMPRESSION_RATIO = 200
EDITOR_FILE_NAME = "codigo_ingresado.py"
IGNORED_PARTS = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    "site-packages",
    "node_modules",
    "dist",
    "build",
}


class InputValidationError(ValueError):
    """Error de entrada mostrado al usuario con un mensaje comprensible."""


def validate_text(content: str, path: str) -> None:
    """Valida tamaño y contenido de una unidad de código fuente."""
    if not content.strip():
        raise InputValidationError(f"El archivo {path} está vacío.")
    if "\x00" in content:
        raise InputValidationError(f"El archivo {path} contiene bytes nulos.")
    size = len(content.encode("utf-8"))
    if size > MAX_FILE_BYTES:
        raise InputValidationError(
            f"El archivo {path} supera el límite de {MAX_FILE_BYTES // 1024} KB."
        )


def decode_bytes(raw: bytes, path: str) -> str:
    """Decodifica bytes UTF-8 con BOM opcional."""
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise InputValidationError(
            f"No se pudo leer {path}: se requiere codificación UTF-8."
        ) from exc


def normalize_zip_path(name: str) -> str:
    """Normaliza y valida la ruta lógica de una entrada ZIP."""
    if not name or "\\" in name or name.startswith("/"):
        raise InputValidationError(f"Ruta ZIP no permitida: {name!r}.")
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or "." in path.parts:
        raise InputValidationError(f"Ruta ZIP no permitida: {name!r}.")
    if any(part in IGNORED_PARTS for part in path.parts):
        return ""
    if path.suffix.lower() != ".py":
        return ""
    return str(path)


def source_from_editor(code: str) -> list[SourceFile]:
    """Convierte el contenido del editor en una fuente validada."""
    validate_text(code, EDITOR_FILE_NAME)
    return [SourceFile(EDITOR_FILE_NAME, code)]


def sources_from_zip(raw: bytes, label: str) -> list[SourceFile]:
    """Lee entradas Python de un ZIP sin extraerlas a disco."""
    if len(raw) > MAX_TOTAL_BYTES:
        raise InputValidationError("El ZIP supera el tamaño total permitido.")
    sources: list[SourceFile] = []
    total = 0
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            infos = archive.infolist()
            if len(infos) > MAX_ZIP_ENTRIES:
                raise InputValidationError("El ZIP contiene demasiadas entradas.")
            for info in infos:
                if info.is_dir():
                    continue
                path = normalize_zip_path(info.filename)
                if not path:
                    continue
                if info.flag_bits & 0x1:
                    raise InputValidationError(f"Entrada cifrada no permitida: {path}.")
                if info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                    raise InputValidationError(f"Compresión no admitida en {path}.")
                if info.file_size > MAX_FILE_BYTES:
                    raise InputValidationError(f"El archivo {path} es demasiado grande.")
                ratio = info.file_size / max(info.compress_size, 1)
                if ratio > MAX_COMPRESSION_RATIO:
                    raise InputValidationError(f"Compresión sospechosa detectada en {path}.")
                total += info.file_size
                if total > MAX_TOTAL_BYTES:
                    raise InputValidationError("El ZIP supera el tamaño total descomprimido.")
                content = decode_bytes(archive.read(info), path)
                validate_text(content, path)
                sources.append(SourceFile(path, content))
    except zipfile.BadZipFile as exc:
        raise InputValidationError(f"El archivo {label} no es un ZIP válido.") from exc
    if len(sources) > MAX_FILES:
        raise InputValidationError(f"El ZIP contiene más de {MAX_FILES} archivos Python.")
    return sources


def sources_from_uploads(uploads: list[Any]) -> list[SourceFile]:
    """Valida archivos `.py` y proyectos ZIP subidos desde la interfaz."""
    if not uploads:
        return []
    if len(uploads) > MAX_FILES:
        raise InputValidationError(f"Se pueden procesar como máximo {MAX_FILES} archivos.")
    sources: list[SourceFile] = []
    total = 0
    for upload in uploads:
        original_name = Path(upload.name).name
        suffix = Path(original_name).suffix.lower()
        raw = upload.getvalue()
        if suffix == ".zip":
            zip_sources = sources_from_zip(raw, original_name)
            for item in zip_sources:
                total += len(item.content.encode("utf-8"))
                sources.append(item)
        elif suffix == ".py":
            content = decode_bytes(raw, original_name)
            validate_text(content, original_name)
            total += len(content.encode("utf-8"))
            sources.append(SourceFile(original_name, content))
        else:
            raise InputValidationError(f"Formato no admitido: {original_name}.")
        if total > MAX_TOTAL_BYTES:
            raise InputValidationError("El conjunto de archivos supera el tamaño permitido.")
    if len(sources) > MAX_FILES:
        raise InputValidationError(f"Se pueden procesar como máximo {MAX_FILES} archivos.")
    paths = [item.path for item in sources]
    if len(set(paths)) != len(paths):
        raise InputValidationError(
            "Hay archivos con la misma ruta lógica; no se pueden distinguir en el informe."
        )
    return sources


def write_sandbox_sources(sources: list[SourceFile], directory: Path) -> dict[int, Path]:
    """Escribe copias con nombres controlados en un directorio temporal."""
    mapping: dict[int, Path] = {}
    for index, source in enumerate(sources):
        sandbox_path = directory / f"source_{index:04d}.py"
        sandbox_path.write_text(source.content, encoding="utf-8")
        mapping[index] = sandbox_path
    return mapping
