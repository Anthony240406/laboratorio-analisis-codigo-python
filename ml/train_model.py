"""Entrenamiento del clasificador binario con el dataset real AIGCodeSet."""

from __future__ import annotations

import argparse
import json
import platform
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from typing import Any

import joblib
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction import DictVectorizer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import FeatureUnion, Pipeline

from ml.classifier import (
    CLASSIFIERS,
    CONFUSION_IMAGE,
    EVALUATION_FILE,
    LABELS,
    METADATA_FILE,
    MODEL_FILE,
    SCHEMA_VERSION,
)
from ml.dataset import (
    DATASET_NAME,
    DEFAULT_OUTPUT,
    DEFAULT_RAW_DIR,
    LICENSE,
    RAW_FILES,
    SOURCE_URL,
    raw_file_checksums,
)
from ml.feature_extractor import extract_features
from ml.pipeline_components import (
    CodeTextExtractor,
    ProbabilitySVC,
    StructuralExtractor,
)

RANDOM_STATE = 42
ABSTENTION_MARGIN = 0.10
OUTER_SPLITS = 7
INNER_SPLITS = 6
CV_SPLITS = 3
THRESHOLD_GRID = [round(value / 100, 2) for value in range(30, 71)]


def _make_classifier(name: str) -> object:
    """Devuelve el estimador solicitado para el experimento."""
    if name == "logistic":
        return LogisticRegression(
            solver="liblinear",
            max_iter=2000,
            class_weight="balanced",
            random_state=RANDOM_STATE,
        )
    if name == "svm":
        return ProbabilitySVC(
            kernel="linear",
            class_weight="balanced",
            random_state=RANDOM_STATE,
            cache_size=1000,
        )
    if name == "forest":
        return RandomForestClassifier(
            n_estimators=200,
            min_samples_leaf=2,
            class_weight="balanced_subsample",
            random_state=RANDOM_STATE,
            n_jobs=-1,
        )
    raise ValueError(f"Clasificador no reconocido: {name}.")


def build_pipeline(classifier: str = "logistic") -> Pipeline:
    """Construye el pipeline TF-IDF + características estructurales."""
    if classifier not in CLASSIFIERS:
        raise ValueError(f"Clasificador no reconocido: {classifier}.")
    if classifier == "forest":
        features: object = Pipeline(
            [
                ("values", StructuralExtractor()),
                ("dict", DictVectorizer()),
            ]
        )
    else:
        features = FeatureUnion(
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
                                    max_features=8000,
                                    min_df=3,
                                    sublinear_tf=True,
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
        )
    return Pipeline(
        [
            ("features", features),
            ("classifier", _make_classifier(classifier)),
        ]
    )


def load_dataset(path: Path) -> pd.DataFrame:
    """Lee el CSV normalizado y valida las columnas obligatorias."""
    frame = pd.read_csv(path)
    if "problem_id" not in frame.columns and "project_id" in frame.columns:
        frame = frame.rename(columns={"project_id": "problem_id"})
    required = {"code", "label", "problem_id"}
    missing = sorted(required - set(frame.columns))
    if missing:
        raise ValueError(f"El dataset debe contener las columnas {missing}.")
    return frame


def _clean_frame(frame: pd.DataFrame) -> pd.DataFrame:
    """Normaliza etiquetas, código y procedencia sin modificar el contenido."""
    required = {"code", "label", "problem_id"}
    missing = sorted(required - set(frame.columns))
    if missing:
        raise ValueError(f"El dataset debe contener las columnas {missing}.")
    clean = frame.dropna(subset=["code", "label", "problem_id"]).copy()
    clean["code"] = clean["code"].astype(str).str.strip()
    clean["label"] = clean["label"].astype(str).str.strip().str.lower()
    clean["problem_id"] = clean["problem_id"].astype(str).str.strip()
    clean = clean[clean["code"] != ""]
    unknown = sorted(set(clean["label"]) - set(LABELS))
    if unknown:
        raise ValueError(f"Etiquetas no reconocidas: {unknown}.")
    if clean["problem_id"].nunique() < 2 or clean["label"].nunique() < 2:
        raise ValueError(
            "El dataset debe incluir al menos dos proyectos y dos etiquetas distintos "
            "en 'problem_id' y 'label'."
        )
    if clean.empty:
        raise ValueError("El dataset no contiene filas válidas.")
    return clean.reset_index(drop=True)


def _records(frame: pd.DataFrame) -> list[dict]:
    """Construye los registros con código y características ya extraídas."""
    return [
        {"code": code, "features": extract_features(code)}
        for code in frame["code"].tolist()
    ]


def split_by_problem(frame: pd.DataFrame) -> dict[str, np.ndarray]:
    """Separa entrenamiento, validación y prueba sin mezclar proyectos."""
    labels = frame["label"].to_numpy()
    groups = frame["problem_id"].to_numpy()
    outer = StratifiedGroupKFold(
        n_splits=OUTER_SPLITS, shuffle=True, random_state=RANDOM_STATE
    )
    train_validation_idx, test_idx = next(outer.split(frame, labels, groups))
    inner = StratifiedGroupKFold(
        n_splits=INNER_SPLITS, shuffle=True, random_state=RANDOM_STATE
    )
    train_rel, validation_rel = next(
        inner.split(
            frame.iloc[train_validation_idx],
            labels[train_validation_idx],
            groups[train_validation_idx],
        )
    )
    train_idx = train_validation_idx[train_rel]
    validation_idx = train_validation_idx[validation_rel]
    overlap = set(groups[train_idx]) & set(groups[validation_idx]) | set(
        groups[train_idx]
    ) & set(groups[test_idx]) | set(groups[validation_idx]) & set(groups[test_idx])
    if overlap:
        raise ValueError("Hay proyectos repetidos entre particiones.")
    return {
        "train": train_idx,
        "validation": validation_idx,
        "test": test_idx,
    }


def cross_validation(
    frame: pd.DataFrame,
    classifier: str = "logistic",
    n_splits: int = CV_SPLITS,
    random_state: int = RANDOM_STATE,
) -> list[float]:
    """Evalúa F1 macro con validación cruzada agrupada por proyecto."""
    labels = frame["label"].to_numpy()
    groups = frame["problem_id"].to_numpy()
    records = _records(frame)
    splitter = StratifiedGroupKFold(
        n_splits=n_splits, shuffle=True, random_state=random_state
    )
    scores: list[float] = []
    for train_idx, validation_idx in splitter.split(frame, labels, groups):
        pipeline = build_pipeline(classifier)
        pipeline.fit([records[i] for i in train_idx], labels[train_idx])
        predicted = pipeline.predict([records[i] for i in validation_idx])
        scores.append(
            round(float(f1_score(labels[validation_idx], predicted, average="macro", zero_division=0)), 4)
        )
    return scores


def _probabilities_ia(pipeline: Pipeline, records: list[dict]) -> np.ndarray | None:
    """Devuelve P(IA) para cada registro cuando está disponible."""
    classifier = pipeline.named_steps.get("classifier")
    classes = list(getattr(classifier, "classes_", []))
    if "ia" not in classes or not hasattr(pipeline, "predict_proba"):
        return None
    probabilities = pipeline.predict_proba(records)
    return np.asarray(probabilities[:, classes.index("ia")], dtype=float)


def _choose_threshold(labels: np.ndarray, probabilities: np.ndarray | None) -> tuple[float, float]:
    """Selecciona el umbral que maximiza F1 macro en validación."""
    if probabilities is None:
        return 0.5, 0.0
    best_threshold = 0.5
    best_score = -1.0
    for threshold in THRESHOLD_GRID:
        predicted = np.where(probabilities >= threshold, "ia", "humano")
        score = float(f1_score(labels, predicted, average="macro", zero_division=0))
        if score > best_score:
            best_threshold = threshold
            best_score = score
    return best_threshold, round(best_score, 4)


def _classification_metrics(
    labels: np.ndarray,
    predicted: list[str],
    probabilities: np.ndarray | None,
    threshold: float,
    validation_f1: float,
    splits: dict[str, int],
    cv_results: dict[str, Any],
) -> dict[str, Any]:
    """Calcula métricas reales de la partición de prueba."""
    hard = (
        ["ia" if value >= threshold else "humano" for value in probabilities]
        if probabilities is not None
        else list(predicted)
    )
    precision, recall, f1, support = precision_recall_fscore_support(
        labels, hard, labels=list(LABELS), zero_division=0
    )
    weights = support.astype(float) / support.sum() if support.sum() else np.zeros(len(LABELS))
    binary_labels = (labels == "ia").astype(int)
    metrics: dict[str, Any] = {
        "accuracy": round(float(accuracy_score(labels, hard)), 4),
        "balanced_accuracy": round(float(balanced_accuracy_score(labels, hard)), 4),
        "precision_weighted": round(float(np.dot(precision, weights)), 4),
        "recall_weighted": round(float(np.dot(recall, weights)), 4),
        "f1_weighted": round(float(np.dot(f1, weights)), 4),
        "f1_macro": round(float(f1_score(labels, hard, average="macro", zero_division=0)), 4),
        "precision_por_clase": {
            label: round(float(value), 4) for label, value in zip(LABELS, precision)
        },
        "recall_por_clase": {
            label: round(float(value), 4) for label, value in zip(LABELS, recall)
        },
        "f1_por_clase": {label: round(float(value), 4) for label, value in zip(LABELS, f1)},
        "soporte_por_clase": {label: int(value) for label, value in zip(LABELS, support)},
        "confusion_matrix": confusion_matrix(labels, hard, labels=list(LABELS)).tolist(),
        "labels_matrix": list(LABELS),
        "decision_threshold": threshold,
        "abstention_margin": ABSTENTION_MARGIN,
        "validation_f1_macro": validation_f1,
        "cv_results": cv_results,
        "splits": splits,
    }
    if probabilities is not None and len(np.unique(binary_labels)) == 2:
        metrics["roc_auc"] = round(float(roc_auc_score(binary_labels, probabilities)), 4)
        metrics["average_precision"] = round(
            float(average_precision_score(binary_labels, probabilities)), 4
        )
        lower = threshold - ABSTENTION_MARGIN
        upper = threshold + ABSTENTION_MARGIN
        metrics["abstention_rate"] = round(
            float(np.mean((probabilities >= lower) & (probabilities <= upper))), 4
        )
    else:
        metrics["roc_auc"] = None
        metrics["average_precision"] = None
        metrics["abstention_rate"] = None
    return metrics


def _save_confusion_matrix(matrix: list[list[int]], destination: Path) -> None:
    """Guarda la matriz de confusión como PNG local."""
    figure, axes = plt.subplots(figsize=(4.6, 3.8))
    image = axes.imshow(matrix, cmap="Blues")
    axes.set_xticks([0, 1])
    axes.set_yticks([0, 1])
    axes.set_xticklabels(LABELS)
    axes.set_yticklabels(LABELS)
    axes.set_xlabel("Etiqueta estimada")
    axes.set_ylabel("Etiqueta real")
    axes.set_title("Clasificador IA: matriz de confusión")
    for row in range(len(LABELS)):
        for column in range(len(LABELS)):
            axes.text(
                column,
                row,
                str(matrix[row][column]),
                ha="center",
                va="center",
                color="white" if matrix[row][column] > max(map(max, matrix)) / 2 else "black",
            )
    figure.colorbar(image, ax=axes, shrink=0.8)
    figure.tight_layout()
    figure.savefig(destination, dpi=150)
    plt.close(figure)


def train(
    dataset_path: Path,
    models_dir: Path,
    classifier: str = "logistic",
    force: bool = False,
    dataset_info: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Entrena, selecciona, valida por proyectos y guarda los artefactos."""
    frame = _clean_frame(load_dataset(dataset_path))
    targets = [
        models_dir / MODEL_FILE,
        models_dir / METADATA_FILE,
        models_dir / EVALUATION_FILE,
        models_dir / CONFUSION_IMAGE,
    ]
    if any(target.exists() for target in targets) and not force:
        raise FileExistsError("Ya existen artefactos; use --force para sobrescribirlos.")

    splits = split_by_problem(frame)
    train_frame = frame.iloc[splits["train"]]
    validation_frame = frame.iloc[splits["validation"]]
    test_frame = frame.iloc[splits["test"]]
    train_records = _records(train_frame)
    validation_records = _records(validation_frame)
    test_records = _records(test_frame)
    train_labels = train_frame["label"].to_numpy()
    validation_labels = validation_frame["label"].to_numpy()
    test_labels = test_frame["label"].to_numpy()

    candidates = CLASSIFIERS if classifier == "auto" else (classifier,)
    if classifier != "auto" and classifier not in CLASSIFIERS:
        raise ValueError(f"Clasificador no reconocido: {classifier}.")
    cv_results: dict[str, Any] = {}
    for name in candidates:
        scores = cross_validation(train_frame, name)
        cv_results[name] = {
            "scores": scores,
            "mean_f1_macro": round(float(np.mean(scores)), 4),
            "std_f1_macro": round(float(np.std(scores)), 4),
        }
    selected = (
        max(cv_results, key=lambda key: cv_results[key]["mean_f1_macro"])
        if classifier == "auto"
        else classifier
    )

    calibration_pipeline = build_pipeline(selected)
    calibration_pipeline.fit(train_records, train_labels)
    validation_probabilities = _probabilities_ia(calibration_pipeline, validation_records)
    threshold, validation_f1 = _choose_threshold(validation_labels, validation_probabilities)

    final_pipeline = build_pipeline(selected)
    fitting_records = train_records + validation_records
    fitting_labels = np.concatenate([train_labels, validation_labels])
    final_pipeline.fit(fitting_records, fitting_labels)
    test_probabilities = _probabilities_ia(final_pipeline, test_records)
    predictions = [str(value) for value in final_pipeline.predict(test_records)]

    split_sizes = {
        "train": len(train_frame),
        "validation": len(validation_frame),
        "test": len(test_frame),
        "total": len(frame),
    }
    metrics = _classification_metrics(
        test_labels,
        predictions,
        test_probabilities,
        threshold,
        validation_f1,
        split_sizes,
        cv_results,
    )

    metadata: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "trained_at": datetime.now(UTC).isoformat(),
        "classifier": selected,
        "labels": list(LABELS),
        "dataset": dataset_info or {"path": str(dataset_path)},
        "dataset_name": DATASET_NAME,
        "dataset_source": SOURCE_URL,
        "license": LICENSE,
        "group_column": "problem_id",
        "provenance_columns": [
            "problem_id",
            "submission_id",
            "source_model",
            "status_in_folder",
            "source_file",
            "source",
        ],
        "excluded_predictors": ["submission_id", "source_model", "status_in_folder"],
        "vectorizer": "TF-IDF char_wb 3-5 y características estructurales",
        "probability_scoring": (
            "Regresión logística y bosque: predict_proba; SVM: sigmoide sobre margen de decisión."
        ),
        "decision_threshold": threshold,
        "abstention_margin": ABSTENTION_MARGIN,
        "python_version": platform.python_version(),
        "sklearn_version": version("scikit-learn"),
        "numpy_version": version("numpy"),
        "pandas_version": version("pandas"),
        "joblib_version": version("joblib"),
        "metrics": metrics,
        "warning": "La estimación no demuestra la autoría del código.",
    }

    models_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(final_pipeline, models_dir / MODEL_FILE)
    (models_dir / METADATA_FILE).write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )
    (models_dir / EVALUATION_FILE).write_text(
        json.dumps(
            {
                "dataset": metadata["dataset"],
                "classifier": selected,
                "metrics": metrics,
                "trained_at": metadata["trained_at"],
                "sklearn_version": metadata["sklearn_version"],
            },
            ensure_ascii=False,
            indent=2,
            default=str,
        ),
        encoding="utf-8",
    )
    _save_confusion_matrix(metrics["confusion_matrix"], models_dir / CONFUSION_IMAGE)
    return metadata


def main() -> None:
    """Interfaz de línea de comandos del entrenamiento."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--models-dir", type=Path, default=Path("models"))
    parser.add_argument(
        "--classifier",
        choices=(*CLASSIFIERS, "auto"),
        default="auto",
        help="Estimador fijo o 'auto' para elegir por F1 macro en validación.",
    )
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    args = parser.parse_args()

    checksums = raw_file_checksums(args.raw_dir)
    dataset_info = {
        "name": DATASET_NAME,
        "source": SOURCE_URL,
        "license": LICENSE,
        "path": str(args.dataset),
        "label_mapping": {"0": "humano", "1": "ia"},
        "raw_files": [
            {
                "name": name,
                "url": f"{SOURCE_URL}/resolve/main/data/{name}",
                "sha256": checksums.get(name, "no descargado localmente"),
            }
            for name in RAW_FILES.values()
        ],
    }
    metadata = train(
        args.dataset,
        args.models_dir,
        classifier=args.classifier,
        force=args.force,
        dataset_info=dataset_info,
    )
    metrics = metadata["metrics"]
    print(
        f"Modelo {metadata['classifier']} guardado en {args.models_dir}. "
        f"F1 macro={metrics['f1_macro']}, ROC-AUC={metrics['roc_auc']}, "
        f"F1 validación={metrics['validation_f1_macro']}."
    )


if __name__ == "__main__":
    main()
