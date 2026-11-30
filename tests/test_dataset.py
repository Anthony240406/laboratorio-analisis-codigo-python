"""Pruebas de descarga y normalización del dataset AIGCodeSet."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from ml.dataset import (
    RAW_FILES,
    SOURCE_URL,
    download_raw,
    prepare_dataset,
    raw_file_checksums,
)

AI_CODE = """def resolver(valores):
    total = 0
    for valor in valores:
        total += valor
    return total
"""

HUMAN_CODE = """def calcular(numeros):
    resultado = 0
    for numero in numeros:
        resultado = resultado + numero
    return resultado
"""

SHORT_CODE = "print('hola')\n"


def _write_raw_files(raw_dir: Path, ai_rows: list[dict], human_rows: list[dict]) -> None:
    raw_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(ai_rows).to_csv(raw_dir / RAW_FILES["ia"], index=False)
    pd.DataFrame(human_rows).to_csv(raw_dir / RAW_FILES["humano"], index=False)


def _ai_row(problem: str, code: str = AI_CODE) -> dict:
    return {
        "problem_id": problem,
        "submission_id": f"s-{problem}",
        "LLM": "GEMINI",
        "status_in_folder": "Runtime",
        "code": code,
        "label": 1,
    }


def _human_row(problem: str, code: str = HUMAN_CODE) -> dict:
    return {
        "problem_id": problem,
        "submission_id": f"s-{problem}",
        "LLM": "Human",
        "status_in_folder": "Accepted",
        "code": code,
        "label": 0,
    }


def test_prepare_dataset_normalizes_binary_labels_and_provenance(tmp_path) -> None:
    raw_dir = tmp_path / "raw"
    _write_raw_files(
        raw_dir,
        [_ai_row("p1"), _ai_row("p2")],
        [_human_row("p1"), _human_row("p2")],
    )
    output = tmp_path / "processed.csv"

    report = prepare_dataset(raw_dir, output)
    frame = pd.read_csv(output)

    assert set(frame["label"]) == {"humano", "ia"}
    assert {
        "code",
        "label",
        "problem_id",
        "submission_id",
        "source_model",
        "status_in_folder",
        "source_file",
        "source",
    }.issubset(frame.columns)
    assert frame["source"].eq(SOURCE_URL).all()
    assert set(frame.loc[frame["label"] == "ia", "source_model"]) == {"GEMINI"}
    assert report.problem_ids == 2
    assert report.rows_by_label == {"humano": 2, "ia": 2}


def test_prepare_dataset_discards_short_and_duplicate_rows(tmp_path) -> None:
    raw_dir = tmp_path / "raw"
    _write_raw_files(
        raw_dir,
        [_ai_row("p1"), _ai_row("p2"), _ai_row("p3", SHORT_CODE), _ai_row("p2")],
        [_human_row("p1"), _human_row("p2"), _human_row("p3", SHORT_CODE)],
    )
    output = tmp_path / "processed.csv"

    report = prepare_dataset(raw_dir, output)
    frame = pd.read_csv(output)

    assert len(frame) == 4
    assert report.discarded["codigo_demasiado_corto"] >= 2
    assert report.discarded["pocas_lineas"] >= 2
    assert report.discarded["duplicados"] >= 1
    assert not frame.duplicated(subset=["problem_id", "label", "code"]).any()


def test_download_raw_omits_existing_files_and_returns_checksums(tmp_path) -> None:
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    for name in RAW_FILES.values():
        (raw_dir / name).write_text("contenido local", encoding="utf-8")

    downloaded = download_raw(raw_dir)
    checksums = raw_file_checksums(raw_dir)

    assert set(downloaded) == set(RAW_FILES.values())
    assert all(path.read_text(encoding="utf-8") == "contenido local" for path in downloaded.values())
    assert set(checksums) == set(RAW_FILES.values())
    assert all(len(value) == 64 for value in checksums.values())
