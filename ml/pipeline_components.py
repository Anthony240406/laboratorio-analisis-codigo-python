"""Componentes reutilizables del pipeline del clasificador local."""

from __future__ import annotations

import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.svm import SVC, LinearSVC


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


class ProbabilitySVC(SVC):
    """SVM lineal rápido con puntuación de IA por sigmoide del margen."""

    def fit(self, X: object, y: object, sample_weight: object = None) -> ProbabilitySVC:
        self._estimator = LinearSVC(
            C=float(self.C),
            class_weight=self.class_weight,
            random_state=self.random_state,
            max_iter=5000,
        )
        self._estimator.fit(X, y, sample_weight=sample_weight)
        self.classes_ = self._estimator.classes_
        self.n_features_in_ = self._estimator.n_features_in_
        return self

    def decision_function(self, X: object) -> np.ndarray:
        return self._estimator.decision_function(X)

    def predict(self, X: object) -> np.ndarray:
        return self._estimator.predict(X)

    def predict_proba(self, X: object) -> np.ndarray:
        margin = np.asarray(self.decision_function(X), dtype=float)
        score = 1.0 / (1.0 + np.exp(-np.clip(margin, -30, 30)))
        classes = list(self.classes_)
        if "ia" not in classes:
            raise ValueError("El clasificador no fue entrenado con la etiqueta 'ia'.")
        probability_ia = score if classes.index("ia") == 1 else 1.0 - score
        return np.column_stack([1.0 - probability_ia, probability_ia])
