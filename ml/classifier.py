"""Carga y uso del clasificador entrenado por el proyecto."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from joblib import load

from ml.feature_extractor import extract_features

logger = logging.getLogger(__name__)

SCHEMA_VERSION = 2
MODEL_FILE = "ai_classifier.joblib"
METADATA_FILE = "training_metadata.json"
EVALUATION_FILE = "evaluation_metrics.json"
CONFUSION_IMAGE = "confusion_matrix.png"
LABELS = ("humano", "ia")
CLASSIFIERS = ("logistic", "svm", "forest")
MIN_CODE_CHARS = 40
MIN_CODE_LINES = 5


@dataclass(frozen=True)
class ClassifierBundle:
    """Modelo local y metadatos verificados antes de su uso."""

    pipeline: object
    metadata: dict


@dataclass(frozen=True)
class Prediction:
    """Estimación estructurada con abstención y probabilidad de IA."""

    label: str
    confidence: float | None
    probability_ia: float | None
    abstained: bool
    reason: str
    text: str


def models_directory() -> Path:
    """Devuelve el directorio de artefactos entrenados por el proyecto."""
    return Path(__file__).resolve().parents[1] / "models"


def _version_prefix(value: str) -> str:
    """Devuelve la pareja mayor.menor de una versión instalada."""
    return ".".join(value.split(".")[:2])


def _installed_sklearn() -> str:
    """Devuelve la versión instalada de scikit-learn."""
    try:
        return version("scikit-learn")
    except PackageNotFoundError:
        return "desconocida"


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
        if metadata.get("classifier") not in CLASSIFIERS:
            raise ValueError("Estimador del modelo no reconocido.")
        metrics = metadata.get("metrics")
        if not isinstance(metrics, dict) or not metrics:
            raise ValueError("Faltan métricas de validación.")
        expected_sklearn = metadata.get("sklearn_version")
        installed_sklearn = _installed_sklearn()
        if expected_sklearn and _version_prefix(str(expected_sklearn)) != _version_prefix(
            installed_sklearn
        ):
            raise ValueError("Versión de scikit-learn incompatible con el artefacto.")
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


def _record(code: str) -> dict:
    """Construye el registro admitido por el pipeline."""
    return {"code": code, "features": extract_features(code)}


def _probability_ia(pipeline: object, record: dict) -> float | None:
    """Obtiene P(IA) si el estimador expone probabilidades."""
    if not hasattr(pipeline, "predict_proba"):
        return None
    probabilities = pipeline.predict_proba([record])[0]
    classifier = pipeline.named_steps.get("classifier")
    classes = list(getattr(classifier, "classes_", []))
    if "ia" not in classes or len(classes) != len(probabilities):
        return None
    return float(probabilities[classes.index("ia")])


def predict_details(bundle: ClassifierBundle, code: str) -> Prediction:
    """Estima la clase con umbral y abstención; nunca demuestra autoría."""
    record = _record(code)
    probability = _probability_ia(bundle.pipeline, record)
    threshold = float(bundle.metadata.get("decision_threshold", 0.5))
    margin = float(bundle.metadata.get("abstention_margin", 0.1))

    if probability is None:
        label = str(bundle.pipeline.predict([record])[0])
        confidence: float | None = None
        return Prediction(
            label=label,
            confidence=confidence,
            probability_ia=None,
            abstained=False,
            reason="El estimador no expone probabilidades.",
            text=f"{label} (sin probabilidad)",
        )

    if len(code.strip()) < MIN_CODE_CHARS or len(code.splitlines()) < MIN_CODE_LINES:
        return Prediction(
            label="insuficiente",
            confidence=None,
            probability_ia=probability,
            abstained=True,
            reason="Muestra demasiado pequeña para estimar con fiabilidad.",
            text=f"insuficiente (muestra pequeña, P(IA)={probability:.2f})",
        )

    if threshold - margin <= probability <= threshold + margin:
        return Prediction(
            label="insuficiente",
            confidence=None,
            probability_ia=probability,
            abstained=True,
            reason="Probabilidad dentro de la zona de abstención.",
            text=f"insuficiente (zona de abstención, P(IA)={probability:.2f})",
        )

    label = "ia" if probability >= threshold else "humano"
    confidence = probability if label == "ia" else 1 - probability
    return Prediction(
        label=label,
        confidence=confidence,
        probability_ia=probability,
        abstained=False,
        reason="Probabilidad fuera de la zona de abstención.",
        text=f"{label} (confianza {confidence:.0%}, P(IA)={probability:.2f})",
    )


def predict(bundle: ClassifierBundle, code: str) -> str:
    """Estima una etiqueta con el modelo validado; nunca demuestra autoría."""
    record = _record(code)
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
