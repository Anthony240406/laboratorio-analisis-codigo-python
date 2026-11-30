"""Descarga y normalización del dataset real AIGCodeSet."""

from __future__ import annotations

import argparse
import hashlib
import shutil
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

DATASET_NAME = "AIGCodeSet"
SOURCE_URL = "https://huggingface.co/datasets/basakdemirok/AIGCodeSet"
LICENSE = "CDLA Permissive 2.0"
RAW_FILES = {
    "ia": "created_dataset_with_llms.csv",
    "humano": "human_selected_dataset.csv",
}
LABEL_BY_VALUE = {0: "humano", 1: "ia"}
DEFAULT_RAW_DIR = Path("data/raw/AIGCodeSet")
DEFAULT_OUTPUT = Path("data/AIGCodeSet_processed.csv")
MIN_CHARS = 40
MIN_LINES = 5

OUTPUT_COLUMNS = (
    "code",
    "label",
    "problem_id",
    "submission_id",
    "source_model",
    "status_in_folder",
    "source_file",
    "source",
)


@dataclass(frozen=True)
class PreparationReport:
    """Resumen de filas conservadas y descartadas al normalizar."""

    rows_by_label: dict[str, int]
    discarded: dict[str, int]
    problem_ids: int
    checksums: dict[str, str]

    def summary(self) -> str:
        """Devuelve un resumen legible para la línea de comandos."""
        labels = ", ".join(f"{key}={value}" for key, value in sorted(self.rows_by_label.items()))
        drops = ", ".join(f"{key}={value}" for key, value in sorted(self.discarded.items()))
        return f"Filas por etiqueta: {labels}. Descartadas: {drops}. Proyectos: {self.problem_ids}."


def raw_file_checksums(raw_dir: Path = DEFAULT_RAW_DIR) -> dict[str, str]:
    """Calcula SHA-256 de los CSV originales presentes."""
    result: dict[str, str] = {}
    for name in RAW_FILES.values():
        path = raw_dir / name
        if path.is_file():
            result[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def download_raw(
    raw_dir: Path = DEFAULT_RAW_DIR,
    timeout: int = 120,
    force: bool = False,
) -> dict[str, Path]:
    """Descarga los CSV originales de AIGCodeSet si no existen localmente."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    downloaded: dict[str, Path] = {}
    for name in RAW_FILES.values():
        destination = raw_dir / name
        if destination.is_file() and destination.stat().st_size > 0 and not force:
            downloaded[name] = destination
            continue
        url = f"{SOURCE_URL}/resolve/main/data/{name}"
        with (
            urllib.request.urlopen(url, timeout=timeout) as response,
            destination.open("wb") as handle,
        ):
            shutil.copyfileobj(response, handle)
        if destination.stat().st_size == 0:
            raise ValueError(f"La descarga de {name} produjo un archivo vacío.")
        downloaded[name] = destination
    return downloaded


def prepare_dataset(
    raw_dir: Path = DEFAULT_RAW_DIR,
    output: Path = DEFAULT_OUTPUT,
    min_chars: int = MIN_CHARS,
    min_lines: int = MIN_LINES,
) -> PreparationReport:
    """Normaliza los CSV reales y guarda un dataset binario con procedencia."""
    frames: list[pd.DataFrame] = []
    discarded = {
        "etiqueta_desconocida": 0,
        "sin_codigo": 0,
        "codigo_demasiado_corto": 0,
        "pocas_lineas": 0,
        "duplicados": 0,
    }
    for name in RAW_FILES.values():
        path = raw_dir / name
        if not path.is_file():
            raise FileNotFoundError(f"No existe el archivo original {path}.")
        frame = pd.read_csv(path)
        required = {"code", "label", "problem_id", "submission_id"}
        missing = sorted(required - set(frame.columns))
        if missing:
            raise ValueError(f"{name} no contiene las columnas {missing}.")
        frame = frame.copy()
        frame["label_texto"] = frame["label"].map(LABEL_BY_VALUE)
        discarded["etiqueta_desconocida"] += int(frame["label_texto"].isna().sum())
        frame = frame[frame["label_texto"].notna()]
        if frame.empty:
            continue
        if "LLM" not in frame:
            frame["LLM"] = "desconocido"
        if "status_in_folder" not in frame:
            frame["status_in_folder"] = "desconocido"
        frame["label"] = frame["label_texto"]
        frame["source_model"] = frame["LLM"].fillna("desconocido").astype(str)
        frame["status_in_folder"] = frame["status_in_folder"].fillna("desconocido").astype(str)
        frame["source_file"] = name
        frame["source"] = SOURCE_URL
        frame["code"] = frame["code"].fillna("").astype(str).str.strip()
        discarded["sin_codigo"] += int((frame["code"] == "").sum())
        too_short = frame["code"].str.len() < min_chars
        discarded["codigo_demasiado_corto"] += int(too_short.sum())
        few_lines = (frame["code"].str.count("\n") + 1) < min_lines
        discarded["pocas_lineas"] += int(few_lines.sum())
        frame = frame[frame["code"].str.len() >= min_chars]
        frame = frame[(frame["code"].str.count("\n") + 1) >= min_lines]
        frames.append(frame[list(OUTPUT_COLUMNS)])

    if not frames:
        raise ValueError("No quedaron filas válidas después de normalizar el dataset.")

    combined = pd.concat(frames, ignore_index=True)
    duplicates = combined.duplicated(subset=["problem_id", "label", "code"])
    discarded["duplicados"] += int(duplicates.sum())
    combined = combined[~duplicates].reset_index(drop=True)

    labels = sorted(combined["label"].unique().tolist())
    if set(labels) != {"humano", "ia"}:
        raise ValueError(f"El dataset normalizado debe ser binario; se obtuvieron {labels}.")
    if combined["problem_id"].nunique() < 2:
        raise ValueError("El dataset normalizado debe incluir al menos dos proyectos.")

    output.parent.mkdir(parents=True, exist_ok=True)
    combined.to_csv(output, index=False, encoding="utf-8")
    return PreparationReport(
        rows_by_label={label: int((combined["label"] == label).sum()) for label in labels},
        discarded=discarded,
        problem_ids=int(combined["problem_id"].nunique()),
        checksums=raw_file_checksums(raw_dir),
    )


def main(argv: list[str] | None = None) -> int:
    """Descarga y prepara el dataset desde la línea de comandos."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--skip-download", action="store_true")
    parser.add_argument("--force-download", action="store_true")
    parser.add_argument("--min-chars", type=int, default=MIN_CHARS)
    parser.add_argument("--min-lines", type=int, default=MIN_LINES)
    args = parser.parse_args(argv)

    if not args.skip_download:
        download_raw(args.raw_dir, force=args.force_download)
    report = prepare_dataset(
        raw_dir=args.raw_dir,
        output=args.output,
        min_chars=args.min_chars,
        min_lines=args.min_lines,
    )
    print(f"Dataset normalizado guardado en {args.output}.")
    print(report.summary())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
