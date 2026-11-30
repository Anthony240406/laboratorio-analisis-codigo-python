"""Prueba de renderizado de la interfaz principal."""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

APP_PATH = Path(__file__).resolve().parents[1] / "app.py"


def test_app_renders_main_sections() -> None:
    app = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
    assert not app.exception
    assert any("Auditor de código Python" in item.value for item in app.title)
    assert any("Analizar código fuente" in str(item) for item in app.button)
