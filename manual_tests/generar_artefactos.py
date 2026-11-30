"""Genera los artefactos binarios y ZIP usados por las pruebas manuales."""

from __future__ import annotations

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

BASE = Path(__file__).resolve().parent
INVALID = BASE / "invalid"


def escribir_binarios() -> None:
    INVALID.mkdir(parents=True, exist_ok=True)
    (INVALID / "MT-09_codigo_vacio.py").write_bytes(b"")
    (INVALID / "MT-11_codificacion_no_utf8.py").write_bytes(b"x = 1\n\xff\xfe\x00")
    (INVALID / "MT-12_archivo_muy_grande.py").write_bytes(b"x = 1\n" * 45_000)


def escribir_zip_proyecto() -> None:
    entradas = {
        "proyecto/README.md": "Proyecto de ejemplo para análisis estático.\n",
        "proyecto/app/main.py": "def sumar(a, b):\n    return a + b\n",
        "proyecto/app/utils.py": "def duplicar(valor):\n    return valor * 2\n",
        "proyecto/tests/test_demo.py": "def test_sumar():\n    assert 1 + 1 == 2\n",
        "proyecto/notas.txt": "Este archivo no debe analizarse.\n",
        "proyecto/.git/config": "[core]\n",
        "proyecto/.venv/lib.py": "variable_venv = 1\n",
        "proyecto/venv/lib.py": "variable_venv_alias = 1\n",
        "proyecto/__pycache__/cache.py": "variable_cache = 1\n",
        "proyecto/site-packages/pkg.py": "variable_pkg = 1\n",
        "proyecto/node_modules/mod.py": "variable_mod = 1\n",
        "proyecto/dist/build.py": "variable_dist = 1\n",
        "proyecto/build/out.py": "variable_build = 1\n",
    }
    with ZipFile(BASE / "proyecto_ejemplo.zip", "w", ZIP_DEFLATED) as archivo:
        for nombre, contenido in entradas.items():
            archivo.writestr(nombre, contenido)


def escribir_zips_invalidos() -> None:
    with ZipFile(INVALID / "MT-13_zip_ruta_manipulada.zip", "w", ZIP_DEFLATED) as archivo:
        archivo.writestr("../evil.py", "raise RuntimeError('ruta manipulada')\n")
    with ZipFile(INVALID / "MT-14_zip_sin_python.zip", "w", ZIP_DEFLATED) as archivo:
        archivo.writestr("proyecto/README.md", "Sin código Python.\n")
        archivo.writestr("proyecto/datos.txt", "datos\n")


def main() -> None:
    escribir_binarios()
    escribir_zip_proyecto()
    escribir_zips_invalidos()


if __name__ == "__main__":
    main()
