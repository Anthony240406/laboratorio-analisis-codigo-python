"""Pruebas de las variantes del clasificador y de la carga segura de artefactos."""

from __future__ import annotations

import json

import pytest
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.svm import SVC

from ml import classifier as classifier_module
from ml.classifier import ClassifierBundle, load_classifier
from ml.train_model import build_pipeline, train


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
