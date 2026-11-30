# Instrucciones permanentes del proyecto

## Objetivo

Prototipo web local para análisis estático de código Python. Tres motores: detección de indicios de IA, detección de errores y detección de malas prácticas. No es un portal institucional ni una landing page.

## Arquitectura

- `app.py`: únicamente interfaz Streamlit y orquestación de la interacción. Sin lógica de análisis.
- `core/`: `models.py` (contratos), `file_manager.py` (lectura/validación), `analyzer.py` (orquestador) y `result_manager.py` (consolidación).
- `modules/`: motores de análisis (IA, errores, malas prácticas). Cada motor devuelve la misma estructura de hallazgos.
- `services/`: envoltorios de herramientas externas (Ruff, Bandit, Radon) y generación de informes.
- `ml/`: extracción de características, clasificador scikit-learn y script de entrenamiento.
- `models/`: artefactos entrenados por el proyecto (nunca artefactos subidos por usuarios).
- `data/`: datasets etiquetados con procedencia documentada; AIGCodeSet real normalizado en `AIGCodeSet_processed.csv`.
- `tests/`: pruebas Pytest de todos los componentes.
- `reports/`: informes generados localmente; no se versionan.

Flujo: entrada -> `core/file_manager.py` -> `core/analyzer.py` -> módulos -> `core/result_manager.py` -> `services/report_service.py` -> UI.

## Convenciones

- Python 3.11+. Tipado en firmas públicas. Docstrings breves en español.
- Cada hallazgo es un `Finding` (dataclass) con: module, file, line, column, rule_id, source_tool, severity, category, title, description, evidence, recommendation, confidence.
- Severity: `critical`, `high`, `medium`, `low`, `info`. La estimación de IA usa su propia escala (`indicios` / `sin_indicios` / `insuficiente`) y nunca usa severity para afirmar autoría.
- El código del usuario NUNCA se ejecuta, importa, evalúa ni envía a servicios externos.
- Ruff y Bandit se invocan con `subprocess.run` sin `shell=True`, con argumentos controlados y timeout.
- ZIP: se leen entradas individualmente; sin `extractall`. Se validan rutas, tamaños, compresión y número de archivos. Se ignoran `.git`, `.venv`, `venv`, `__pycache__`, `site-packages`, `node_modules`, `dist`, `build`.
- Archivos temporales: `tempfile.TemporaryDirectory`, borrados al finalizar.
- La interfaz y los mensajes al usuario son siempre en español. Las excepciones técnicas se registran con `logging`, no se muestran directamente.
- No agregar dependencias sin justificarlas en README.md. Editor nativo: `st.text_area` con fuente monoespaciada.
- No crear datos sintéticos de entrenamiento ni presentar heurísticas como clasificación de modelo.
- Si un componente externo (Ruff, Bandit, Radon u otro) requiere ajuste de versión o API durante la implementación, priorizar el flujo completo funcionando y probado con `pytest` antes de pulir detalles estéticos menores.

## Comandos (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
streamlit run app.py
python -m pytest -q
```

Si PowerShell bloquea la activación: `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`.

## Comandos (Linux/macOS)

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
streamlit run app.py
python -m pytest -q
```

## Verificación obligatoria antes de terminar

1. `python -m pytest -q` (todas las pruebas deben ejecutarse; documentar resultado real).
2. `python -m compileall -q app.py core modules services ml tests`.
3. `python -c "import streamlit, pandas, sklearn, ruff, bandit, radon"` no aplica para ejecutables; verificar con `ruff check .` y `python -m pytest`.
4. Arrancar Streamlit y comprobar que responde el puerto.

## Límites de la etapa actual

Sin autenticación, base de datos, despliegue, landing page, blog ni llamadas a IA externa. El clasificador ML binario usa AIGCodeSet y queda activo mientras los artefactos validados existan en `models/`; si faltan o son incompatibles, se muestra solo el análisis heurístico.
