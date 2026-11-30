"""Entrenamiento del clasificador con un dataset etiquetado real."""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

import joblib
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction import DictVectorizer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.svm import SVC

from ml.classifier import LABELS, METADATA_FILE, MODEL_FILE, SCHEMA_VERSION
from ml.feature_extractor import extract_features


class CodeTextExtractor(BaseEstimator, TransformerMixin):
    """Extrae el campo de texto de cada registro del dataset."""

    def fit(self, X: list[dict], y: object = None) -> CodeTextExtractor:
        return self

    def transform(self, X: list[dict]) -> list[str]:
        return [record["code"] for record in X]


class StructuralExtractor(BaseEstimator, TransformerMixin):
    """Extrae el diccionario de características estructurales."""

    def fit(self, X: list[dict], y: object = None) -> StructuralExtractor:
        return self

    def transform(self, X: list[dict]) -> list[dict]:
        return [record["features"] for record in X]


def build_pipeline(classifier: str = "logistic") -> Pipeline:
    """Construye el pipeline TF-IDF + características estructurales."""
    return Pipeline(
        [
            (
                "features",
                FeatureUnion(
                    [
                        (
                            "text",
                            Pipeline(
                                [
                                    ("codes", CodeTextExtractor()),
                                    (
                                        "tfidf",
                                        TfidfVectorizer(
                                            analyzer="char_wb",
                                            ngram_range=(3, 5),
                                            max_features=20000,
                                            min_df=1,
                                        ),
                                    ),
                                ]
                            ),
                        ),
                        (
                            "structure",
                            Pipeline(
                                [
                                    ("values", StructuralExtractor()),
                                    ("dict", DictVectorizer()),
                                ]
                            ),
                        ),
                    ]
                ),
            ),
            (
                "classifier",
                _make_classifier(classifier),
            ),
        ]
    )


def _make_classifier(name: str):
    """Devuelve el estimador solicitado para el experimento."""
    if name == "logistic":
        return LogisticRegression(max_iter=2000, class_weight="balanced")
    if name == "svm":
        return SVC(kernel="linear", probability=True, class_weight="balanced", random_state=42)
    if name == "forest":
        return RandomForestClassifier(
            n_estimators=200,
            min_samples_leaf=1,
            class_weight="balanced_subsample",
            random_state=42,
        )
    raise ValueError(f"Clasificador no reconocido: {name}.")


def train(dataset_path: Path, models_dir: Path, classifier: str = "logistic") -> dict:
    """Entrena, valida por proyectos y guarda el modelo y sus metadatos."""
    frame = pd.read_csv(dataset_path)
    required = {"code", "label", "project_id"}
    if not required.issubset(frame.columns):
        raise ValueError(f"El dataset debe contener las columnas {sorted(required)}.")
    frame = frame.dropna(subset=["code", "label", "project_id"])
    frame["code"] = frame["code"].astype(str)
    frame["label"] = frame["label"].astype(str).str.lower()
    unknown = sorted(set(frame["label"]) - set(LABELS))
    if unknown:
        raise ValueError(f"Etiquetas no reconocidas: {unknown}.")
    if frame["project_id"].nunique() < 2:
        raise ValueError("Se requieren al menos dos proyectos de procedencia distintos.")

    records = [
        {"code": code, "features": extract_features(code)}
        for code in frame["code"].tolist()
    ]
    labels = frame["label"].tolist()
    groups = frame["project_id"].tolist()
    splitter = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42)
    train_idx, test_idx = next(splitter.split(records, labels, groups))
    if len(test_idx) == 0:
        raise ValueError("La separación por proyectos no produjo conjunto de evaluación.")

    pipeline = build_pipeline(classifier)
    pipeline.fit([records[i] for i in train_idx], [labels[i] for i in train_idx])
    predictions = pipeline.predict([records[i] for i in test_idx])
    expected = [labels[i] for i in test_idx]
    precision, recall, f1, _ = precision_recall_fscore_support(
        expected, predictions, average="weighted", zero_division=0
    )
    accuracy = sum(item == real for item, real in zip(predictions, expected)) / len(expected)
    metrics = {
        "accuracy": round(float(accuracy), 4),
        "precision_weighted": round(float(precision), 4),
        "recall_weighted": round(float(recall), 4),
        "f1_weighted": round(float(f1), 4),
        "confusion_matrix": confusion_matrix(expected, predictions, labels=list(LABELS)).tolist(),
        "labels_matrix": list(LABELS),
        "test_samples": len(test_idx),
        "train_samples": len(train_idx),
    }
    metadata = {
        "schema_version": SCHEMA_VERSION,
        "trained_at": datetime.now(UTC).isoformat(),
        "classifier": classifier,
        "labels": list(LABELS),
        "dataset": str(dataset_path),
        "group_column": "project_id",
        "vectorizer": "TF-IDF char_wb 3-5 + características estructurales",
        "metrics": metrics,
        "warning": "La estimación no demuestra la autoría del código.",
    }
    models_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipeline, models_dir / MODEL_FILE)
    (models_dir / METADATA_FILE).write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return metadata


def main() -> None:
    """Interfaz de línea de comandos del entrenamiento."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=Path("data/dataset.csv"))
    parser.add_argument("--models-dir", type=Path, default=Path("models"))
    parser.add_argument(
        "--classifier",
        choices=("logistic", "svm", "forest"),
        default="logistic",
        help="Estimador empleado en el experimento.",
    )
    args = parser.parse_args()
    metadata = train(args.dataset, args.models_dir, args.classifier)
    print("Entrenamiento completado.")
    print(json.dumps(metadata["metrics"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
