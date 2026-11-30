"""Carga y uso del clasificador experimental entrenado por el proyecto."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from joblib import load

from ml.feature_extractor import extract_features

logger = logging.getLogger(__name__)
SCHEMA_VERSION = 1
MODEL_FILE = "ai_classifier.joblib"
METADATA_FILE = "training_metadata.json"
LABELS = ("humano", "ia", "asistido")


@dataclass(frozen=True)
class ClassifierBundle:
    """Modelo local y metadatos que validan su procedencia."""

    pipeline: Any
    metadata: dict[str, Any]


def models_directory() -> Path:
    """Devuelve el directorio de artefactos entrenados por el proyecto."""
    return Path(__file__).resolve().parents[1] / "models"


def load_classifier() -> ClassifierBundle | None:
    """Carga el modelo solo si existe un artefacto local válido."""
    directory = models_directory()
    model_path = directory / MODEL_FILE
    metadata_path = directory / METADATA_FILE
    if not model_path.is_file() or not metadata_path.is_file():
        return None
    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        if metadata.get("schema_version") != SCHEMA_VERSION:
            raise ValueError("Versión de metadatos no compatible.")
        if set(metadata.get("labels", [])) != set(LABELS):
            raise ValueError("Etiquetas del modelo no reconocidas.")
        if "metrics" not in metadata:
            raise ValueError("Faltan métricas de validación.")
        pipeline = load(model_path)
        return ClassifierBundle(pipeline=pipeline, metadata=metadata)
    except Exception:
        logger.warning("No se pudo cargar el clasificador local", exc_info=True)
        return None


def classifier_status() -> str:
    """Describe la disponibilidad del clasificador para la interfaz."""
    bundle = load_classifier()
    if bundle is None:
        return "No disponible (sin modelo validado)"
    metrics = bundle.metadata.get("metrics", {})
    name = bundle.metadata.get("classifier", "modelo")
    return (
        f"Disponible · {name} · F1 {metrics.get('f1_weighted', 'n/d')} · "
        f"{bundle.metadata.get('trained_at', 'fecha desconocida')}"
    )


def predict(bundle: ClassifierBundle, code: str) -> str:
    """Estima una etiqueta con el modelo validado; nunca demuestra autoría."""
    record = {"code": code, "features": extract_features(code)}
    label = str(bundle.pipeline.predict([record])[0])
    confidence = None
    if hasattr(bundle.pipeline, "predict_proba"):
        probabilities = bundle.pipeline.predict_proba([record])[0]
        classifier = bundle.pipeline.named_steps.get("classifier")
        classes = getattr(classifier, "classes_", None)
        if classes is not None and label in list(classes):
            confidence = float(probabilities[list(classes).index(label)])
    detail = f"confianza {confidence:.0%}" if confidence is not None else "sin probabilidad"
    return f"{label} ({detail})"
