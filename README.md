# Auditor de código Python

Prototipo local para el laboratorio de análisis estático de código fuente Python. Integra tres motores en una sola aplicación web: indicios de generación o asistencia por IA, errores detectables estáticamente y malas prácticas de mantenibilidad.

El código proporcionado por el usuario **nunca se ejecuta, se importa ni se envía a servicios externos**. Ruff y Bandit se invocan como procesos subsidiarios con argumentos controlados, sin `shell=True` y con timeout. Los ZIP se leen entrada por entrada y los archivos temporales se eliminan al terminar.

## Funcionalidades

- Entrada por editor integrado (`st.text_area`, tipografía monoespaciada) o por archivos `.py`, múltiples archivos y proyectos `.zip`.
- Selección independiente de los tres motores o ejecución conjunta.
- Informe consolidado con filtros por módulo, archivo, severidad y categoría; selección de un hallazgo para ver su explicación.
- Descarga de informes JSON y CSV con fecha, archivos, módulos, resumen, recomendaciones y estado del clasificador de IA.
- Detección de IA con indicadores heurísticos explicables y clasificador ML opcional: nunca afirma autoría.

## Estructura y decisiones técnicas

```text
app.py              Interfaz Streamlit y orquestación de la interacción.
core/models.py      Contratos compartidos (Finding, SourceFile, AiReport, AnalysisResult).
core/file_manager.py  Validación de entradas y copias con nombres controlados en temporal.
core/analyzer.py    Ejecución de los motores seleccionados y avisos de progreso.
core/result_manager.py  Deduplicación, filtrado y resumen de hallazgos.
modules/            Motores: ai_detection, error_detection, bad_practices.
services/           Envoltorios de Ruff, Bandit, Radon y generación de informes.
ml/                 Extracción de características, clasificador y script de entrenamiento.
models/             Artefactos entrenados por este proyecto (modelo, metadatos, métricas y matriz).
data/               Dataset AIGCodeSet original y normalizado, con procedencia documentada.
examples/           Código de demostración para probar la interfaz.
tests/              Pruebas Pytest de todos los componentes.
reports/            Informes locales generados por el usuario; no se versionan.
```

Flujo: entrada → `core/file_manager.py` → `core/analyzer.py` → módulos → `core/result_manager.py` → `services/report_service.py` → interfaz.

La lógica de análisis no vive en `app.py`. Cada motor devuelve `ModuleResult` con una lista de `Finding`; la deduplicación conserva todas las herramientas que coincidieron. La estimación de IA usa su propia escala (`indicios`, `sin_indicios`, `insuficiente`) y nunca usa `severity` para afirmar autoría.

## Dependencias y justificación

| Dependencia | Uso |
|---|---|
| `streamlit` | Interfaz web local y widgets nativos. |
| `pandas` | Tablas de hallazgos, resúmenes y lectura del dataset en entrenamiento. |
| `ruff` | Errores estáticos, nombres no definidos y reglas de calidad (salida JSON). |
| `bandit` | Patrones potencialmente inseguros detectados estáticamente. |
| `radon` | Complejidad ciclomática, Halstead, líneas e índice de mantenibilidad. |
| `scikit-learn` | TF-IDF, clasificador experimental y métricas de validación. |
| `joblib` | Serialización del modelo entrenado; se declara explícitamente porque `ml/` lo importa directamente. |
| `matplotlib` | Generación local de la imagen de la matriz de confusión; sin servicio externo. |
| `pytest` | Pruebas automatizadas de los componentes. |

No se añadieron editores de código ni servicios externos de pago. El resaltado de sintaxis se limita a la fuente monoespaciada nativa; `st.code` se usa para evidencias.

## Instalación

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Si PowerShell bloquea la activación:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Linux/macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Requiere Python 3.11 o superior.

## Ejecución

Desde la raíz del proyecto:

```powershell
streamlit run app.py
```

o en Linux/macOS:

```bash
streamlit run app.py
```

La aplicación queda disponible en `http://localhost:8501`.

## Pruebas y verificación

```powershell
python -m pytest -q
python -m compileall -q app.py core modules services ml tests
ruff check .
```

Resultado real de la verificación inicial: **31 pruebas aprobadas en 19,63 s**; `compileall` y `ruff check .` sin errores; Streamlit respondió `200 ok` en `/_stcore/health`. Tras la corrección de brechas se registró: **40 pruebas aprobadas en 39,93 s**; `compileall` y `ruff check .` sin errores; Streamlit respondió `200 ok` en `/_stcore/health`. Tras integrar AIGCodeSet: **47 pruebas aprobadas en 30,36 s**; `compileall` y `ruff check .` sin errores; Streamlit respondió `200 ok` en `/_stcore/health`.

## Dataset y clasificador de IA

El clasificador se entrena con [AIGCodeSet](https://huggingface.co/datasets/basakdemirok/AIGCodeSet), licencia **CDLA Permissive 2.0**. Los CSV originales se descargan a `data/raw/AIGCodeSet/` y se normalizan a `data/AIGCodeSet_processed.csv`. La etiqueta original `0` se convierte en `humano` y la `1` en `ia`; no existe una tercera clase de «asistido».

```powershell
python -m ml.dataset --raw-dir data/raw/AIGCodeSet --output data/AIGCodeSet_processed.csv
python -m ml.train_model --dataset data/AIGCodeSet_processed.csv --models-dir models --classifier auto --force
```

`python -m ml.dataset` guarda `problem_id`, `submission_id`, `source_model` (columna original `LLM`), `status_in_folder`, `code`, `label` y la fuente del dataset. Descarta código vacío, con menos de 40 caracteres o menos de 5 líneas, y duplicados por proyecto, etiqueta y código. `submission_id`, `source_model` y `status_in_folder` quedan fuera del modelo para no filtrar la procedencia.

`python -m ml.train_model` usa `StratifiedGroupKFold` agrupado por `problem_id` con semilla `42`: 5000 muestras de entrenamiento, 1007 de validación y 999 de prueba; ningún proyecto aparece en dos particiones. Prueba Regresión Logística, SVM lineal y Random Forest con validación cruzada agrupada. Selecciona por F1 macro en validación, ajusta el umbral de decisión en validación y evalúa la prueba una sola vez.

Artefactos generados en `models/`: `ai_classifier.joblib`, `training_metadata.json`, `evaluation_metrics.json` y `confusion_matrix.png`. La versión de scikit-learn queda fijada en `requirements.txt` y se comprueba al cargar el modelo. La versión instalada durante el entrenamiento fue scikit-learn `1.9.1`.

Resultado real del entrenamiento: se seleccionó **Regresión Logística** (F1 macro de validación cruzada: logistic `0.7014`, SVM `0.6995`, forest `0.6356`). En la partición de prueba: exactitud `0.7568`, exactitud equilibrada `0.7138`, F1 macro `0.7227`, F1 ponderado `0.7471`, ROC-AUC `0.8018` y precisión media `0.7634`. Umbral `0.58`, zona de abstención `±0.10` y tasa de abstención en prueba `0.2472`. Matriz de confusión (filas reales, columnas estimadas; orden `humano`, `ia`): `[[553, 72], [171, 203]]`.

La estimación binaria se combina con los indicadores AI000–AI009. Si el modelo entra en la zona de abstención o el código es demasiado pequeño, el estado es `insuficiente`. Si las señales no coinciden, se conservan ambas en la explicación. La interfaz muestra «Clasificador ML activo» cuando el artefacto es válido y «Análisis heurístico activo» cuando no lo está; en ningún caso se afirma autoría.

No se generan muestras sintéticas de entrenamiento y las heurísticas no se presentan como clasificación de modelo. Los CSV originales y el dataset normalizado no se versionan; los artefactos del modelo sí quedan disponibles localmente para ejecutar la aplicación sin repetir el entrenamiento.

## Límites de esta etapa

Sin autenticación, base de datos, despliegue, portal institucional, landing page, blog ni llamadas a IA externa. El análisis es estático: no detecta todos los errores lógicos ni de ejecución.
