"""Pruebas de validación de entradas y ZIP."""

from __future__ import annotations

import io
import zipfile

import pytest

from core.file_manager import (
    MAX_FILE_BYTES,
    InputValidationError,
    decode_bytes,
    normalize_zip_path,
    source_from_editor,
    sources_from_uploads,
    sources_from_zip,
)


class DummyUpload:
    """Simula el objeto de archivo cargado por Streamlit."""

    def __init__(self, name: str, data: bytes) -> None:
        self.name = name
        self.data = data

    def getvalue(self) -> bytes:
        return self.data


def make_zip(entries: dict[str, str]) -> bytes:
    """Construye un ZIP en memoria con las entradas indicadas."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in entries.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def test_editor_with_valid_python() -> None:
    sources = source_from_editor("def suma(a, b):\n    return a + b\n")
    assert len(sources) == 1
    assert sources[0].path == "codigo_ingresado.py"
    assert "def suma" in sources[0].content


def test_editor_with_syntax_error_is_accepted_as_input() -> None:
    sources = source_from_editor("def roto(:\n")
    assert sources[0].content == "def roto(:\n"


def test_editor_empty_is_rejected() -> None:
    with pytest.raises(InputValidationError):
        source_from_editor("   \n\n")


def test_editor_too_large_is_rejected() -> None:
    huge = "x = 1\n" * (MAX_FILE_BYTES // 5 + 10)
    with pytest.raises(InputValidationError):
        source_from_editor(huge)


def test_unsupported_encoding_is_rejected() -> None:
    with pytest.raises(InputValidationError):
        decode_bytes(b"\xff\xfe\x00contenido", "mal.py")


def test_valid_zip_is_read_entry_by_entry() -> None:
    raw = make_zip({"src/main.py": "print('hola')\n", "notes.txt": "texto"})
    sources = sources_from_zip(raw, "proyecto.zip")
    assert [source.path for source in sources] == ["src/main.py"]


def test_zip_with_manipulated_path_is_rejected() -> None:
    with pytest.raises(InputValidationError):
        sources_from_zip(make_zip({"../evil.py": "print(1)\n"}), "mal.zip")
    with pytest.raises(InputValidationError):
        normalize_zip_path("..\\evil.py")


def test_zip_without_python_files_returns_empty() -> None:
    raw = make_zip({"README.md": "# proyecto", "src/.git/config": "x"})
    assert sources_from_zip(raw, "proyecto.zip") == []


def test_ignored_directories_are_skipped() -> None:
    raw = make_zip(
        {
            ".venv/lib.py": "x=1\n",
            "node_modules/a.py": "y=2\n",
            "app.py": "z=3\n",
        }
    )
    assert [source.path for source in sources_from_zip(raw, "p.zip")] == ["app.py"]


def test_uploads_accept_py_and_zip() -> None:
    uploads = [
        DummyUpload("uno.py", b"a = 1\n"),
        DummyUpload("proyecto.zip", make_zip({"pkg/dos.py": "b = 2\n"})),
    ]
    sources = sources_from_uploads(uploads)
    assert [source.path for source in sources] == ["uno.py", "pkg/dos.py"]


def test_duplicate_logical_paths_are_rejected() -> None:
    uploads = [
        DummyUpload("main.py", b"a = 1\n"),
        DummyUpload("proyecto.zip", make_zip({"main.py": "b = 2\n"})),
    ]
    with pytest.raises(InputValidationError, match="misma ruta lógica"):
        sources_from_uploads(uploads)
