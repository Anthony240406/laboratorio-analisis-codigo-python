# Datos

Este directorio queda vacío hasta que se aporte un dataset etiquetado con procedencia documentada.

Formato esperado por `ml/train_model.py`: `data/dataset.csv` con columnas:

- `code`: código fuente completo de la muestra.
- `label`: `humano`, `ia` o `asistido`.
- `project_id`: identificador del proyecto de origen para separar entrenamiento y evaluación.

No se generan muestras sintéticas ni se presentan heurísticas como datos de entrenamiento.
