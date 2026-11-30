# Modelos

Artefactos generados por `python -m ml.train_model`:

- `ai_classifier.joblib`: pipeline con TF-IDF de caracteres, características estructurales y estimador seleccionado.
- `training_metadata.json`: esquema, etiquetas binarias, versión de scikit-learn, umbral, abstención y métricas.
- `evaluation_metrics.json`: métricas de la partición de prueba y resultados de validación cruzada.
- `confusion_matrix.png`: matriz de confusión de la evaluación local.

No se cargan modelos proporcionados por usuarios. El cargador valida esquema, etiquetas, estimador, métricas y versión de scikit-learn; si algo no coincide, el clasificador se muestra como no disponible y solo se aplican las heurísticas.
