# Datos

El dataset utilizado es [AIGCodeSet](https://huggingface.co/datasets/basakdemirok/AIGCodeSet), licencia **CDLA Permissive 2.0**.

Estructura local:

- `raw/AIGCodeSet/created_dataset_with_llms.csv`: muestras generadas por LLM (`label=1`).
- `raw/AIGCodeSet/human_selected_dataset.csv`: muestras humanas (`label=0`).
- `AIGCodeSet_processed.csv`: dataset normalizado y binario generado por `python -m ml.dataset`.

Columnas del dataset normalizado:

- `code`: código fuente completo de la muestra.
- `label`: `humano` o `ia`.
- `problem_id`: identificador del problema de origen; se usa para separar particiones sin filtración.
- `submission_id`: identificador original de la entrega; solo procedencia, nunca predictor.
- `source_model`: valor original de `LLM`; solo procedencia, nunca predictor.
- `status_in_folder`: estado original de la carpeta; solo procedencia, nunca predictor.
- `source_file`: CSV original del que procede la fila.
- `source`: URL del dataset.

La normalización descarta código vacío, con menos de 40 caracteres o menos de 5 líneas, y filas duplicadas por `problem_id`, `label` y `code`. No se generan muestras sintéticas de entrenamiento.
