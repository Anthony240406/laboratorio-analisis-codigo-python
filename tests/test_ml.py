"""Pruebas de las variantes del clasificador y de la carga segura de artefactos."""

from __future__ import annotations

import json

import pandas as pd
import pytest
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.svm import SVC

from ml import classifier as classifier_module
from ml.classifier import ClassifierBundle, load_classifier, predict_details
from ml.train_model import build_pipeline, split_by_problem, train


def test_build_pipeline_supports_three_classifiers() -> None:
    expected = {
        "logistic": LogisticRegression,
        "svm": SVC,
        "forest": RandomForestClassifier,
    }
    for name, estimator in expected.items():
        assert isinstance(build_pipeline(name).named_steps["classifier"], estimator)
    with pytest.raises(ValueError, match="no reconocido"):
        build_pipeline("desconocido")


def test_train_rejects_dataset_without_provenance(tmp_path) -> None:
    dataset = tmp_path / "dataset.csv"
    dataset.write_text("code,label,project_id\n", encoding="utf-8")
    with pytest.raises(ValueError, match="dos proyectos"):
        train(dataset, tmp_path / "models")


def test_invalid_metadata_disables_classifier(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(classifier_module, "models_directory", lambda: tmp_path)
    (tmp_path / classifier_module.MODEL_FILE).write_bytes(b"artefacto")
    (tmp_path / classifier_module.METADATA_FILE).write_text(
        json.dumps({"schema_version": 99}), encoding="utf-8"
    )
    assert load_classifier() is None


def test_classifier_status_shows_the_trained_estimator(monkeypatch) -> None:
    bundle = ClassifierBundle(
        pipeline=object(),
        metadata={
            "classifier": "forest",
            "trained_at": "2026-01-01",
            "metrics": {"f1_weighted": 0.9},
        },
    )
    monkeypatch.setattr(classifier_module, "load_classifier", lambda: bundle)
    assert "forest" in classifier_module.classifier_status()


def test_split_by_problem_prevents_group_leakage() -> None:
    rows: list[dict] = []
    for index in range(8):
        problem = f"p{index}"
        rows.append(
            {
                "code": f"def humano_{index}(valor):\n    return valor + {index}\n",
                "label": "humano",
                "problem_id": problem,
            }
        )
        rows.append(
            {
                "code": f"def ia_{index}(valor):\n    return valor * {index}\n",
                "label": "ia",
                "problem_id": problem,
            }
        )
    frame = pd.DataFrame(rows)

    split = split_by_problem(frame)
    groups = [set(frame.iloc[split[key]]["problem_id"]) for key in ("train", "validation", "test")]

    assert groups[0].isdisjoint(groups[1])
    assert groups[0].isdisjoint(groups[2])
    assert groups[1].isdisjoint(groups[2])
    assert sum(len(indices) for indices in split.values()) == len(frame)


def test_train_writes_binary_metrics_and_verified_artifacts(tmp_path, monkeypatch) -> None:
    rows: list[dict] = []
    for index in range(8):
        problem = f"p{index}"
        rows.append(
            {
                "code": f"def humano_{index}(valor):\n    total = valor + {index}\n    return total\n",
                "label": "humano",
                "problem_id": problem,
            }
        )
        rows.append(
            {
                "code": f"def ia_{index}(valor):\n    total = valor * {index}\n    return total\n",
                "label": "ia",
                "problem_id": problem,
            }
        )
    dataset = tmp_path / "dataset.csv"
    pd.DataFrame(rows).to_csv(dataset, index=False)
    models = tmp_path / "models"

    metadata = train(dataset, models, classifier="logistic", force=True)
    metrics = metadata["metrics"]

    assert metadata["labels"] == ["humano", "ia"]
    assert "asistido" not in json.dumps(metadata, ensure_ascii=False)
    assert (models / classifier_module.MODEL_FILE).is_file()
    assert (models / classifier_module.METADATA_FILE).is_file()
    assert (models / classifier_module.EVALUATION_FILE).is_file()
    assert (models / classifier_module.CONFUSION_IMAGE).is_file()
    assert len(metrics["confusion_matrix"]) == 2
    assert all(len(row) == 2 for row in metrics["confusion_matrix"])
    assert metrics["roc_auc"] is not None
    assert metrics["abstention_rate"] is not None
    assert "cv_results" in metrics

    monkeypatch.setattr(classifier_module, "models_directory", lambda: models)
    bundle = load_classifier()
    assert bundle is not None
    detail = predict_details(bundle, "x = 1\n")
    assert detail.label == "insuficiente"
    assert detail.abstained is True
