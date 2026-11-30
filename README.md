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
models/             Artefactos entrenados por este proyecto (vacío hasta entrenar).
data/               Dataset etiquetado con procedencia documentada (vacío).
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

Resultado real de la verificación inicial: **31 pruebas aprobadas en 19,63 s**; `compileall` y `ruff check .` sin errores; Streamlit respondió `200 ok` en `/_stcore/health`. Tras la corrección de brechas se registró: **40 pruebas aprobadas en 39,93 s**; `compileall` y `ruff check .` sin errores; Streamlit respondió `200 ok` en `/_stcore/health`.

## Estado del clasificador de IA

El clasificador aparece como **no disponible**. No existe dataset etiquetado con procedencia documentada ni modelo validado en `models/`. El formato esperado es `data/dataset.csv` con columnas `code`, `label` (`humano`, `ia`, `asistido`) y `project_id`. El entrenamiento separa entrenamiento y evaluación por proyecto e informa precisión, recall, F1 y matriz de confusión:

```powershell
python -m ml.train_model --dataset data/dataset.csv --models-dir models
```

No se generan muestras sintéticas de entrenamiento y las heurísticas no se presentan como clasificación de modelo.

## Límites de esta etapa

Sin autenticación, base de datos, despliegue, portal institucional, landing page, blog ni llamadas a IA externa. El análisis es estático: no detecta todos los errores lógicos ni de ejecución.
