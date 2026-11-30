# Guía de verificación manual del prototipo

Estado de esta batería: **preparada, pendiente de ejecución**. Los resultados indicados abajo son expectativas derivadas del código y de las pruebas automáticas; **no se han comprobado en el navegador**. Registra los resultados reales a medida que los obtengas.

## 1. Inicio del prototipo

Desde `E:\PROYECTOS TI\prototipo`:

```powershell
.\.venv\Scripts\Activate.ps1
streamlit run app.py
```

Si PowerShell bloquea la activación:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Abrir `http://localhost:8501`. Si el puerto está ocupado, Streamlit propondrá otro; usa el que indique la consola.

Para regenerar los artefactos binarios y los ZIP (si se borran o se modifican):

```powershell
python manual_tests\generar_artefactos.py
```

## 2. Funcionalidades realmente implementadas

| Funcionalidad | Estado observado en el código | Dónde probarla |
| --- | --- | --- |
| Editor de código | `st.text_area` monoespaciado, se analiza como `codigo_ingresado.py`; botón «Limpiar contenido» | Modalidad «Editor» |
| Carga de archivos | `st.file_uploader` múltiple de `.py` y `.zip`; lista «Archivos detectados» | Modalidad «Archivos» |
| Tres motores | Selección conjunta con interruptor «Ejecutar los tres análisis» o selección individual con `st.pills` | Sección «Funcionalidades» |
| Progreso | `st.status` con mensaje por cada módulo ejecutado | Al pulsar «Analizar código fuente» |
| Resultados | Cuatro pestañas: «Resumen general», «Detección de IA», «Errores del código», «Malas prácticas» | Tras analizar |
| Explorador de hallazgos | Filtros por módulo, archivo, severidad y categoría | Pestaña «Resumen general» |
| Informes | Descarga en memoria de JSON y CSV; no se guardan automáticamente en `reports/` | Botones «Descargar informe JSON/CSV» |
| Clasificador ML | Solo se muestra si existen `models/ai_classifier.joblib` y `models/training_metadata.json` válidos | Pestaña «Detección de IA» y barra lateral |

## 3. Herramientas y reglas configuradas por módulo

| Módulo | Herramientas | Reglas y umbrales configurados |
| --- | --- | --- |
| Errores del código | AST propio, Ruff, Bandit | AST: `AST001` sintaxis, `AST002` indentación, `AST003` importaciones. Ruff: `E4,E7,E9,F,B` (timeout 30 s). Bandit: conjunto completo con configuración vacía (timeout 40 s); severidad `critical` para `B102`, `B301`, `B307`, `B506`, `B602` |
| Malas prácticas | AST propio, Radon, Ruff | Radon: complejidad ciclomática >10 aviso y >20 crítico (`RADON001`); índice de mantenibilidad <65 y <50 (`RADON002`). AST: `BP001` >50 líneas, `BP002` >6 parámetros, `BP003` anidamiento >3, `BP004` >8 ramas, `BP005` nombres de función/método <3 caracteres, `BP006` identificadores de una letra salvo `i,j,k,x,y,z,n,m,t,e,f,r,s,a,b` y salvo contexto de bucle/argumento, `BP007` bloques o subestructuras de ≥5 sentencias similares (máximo 100 ventanas). Ruff: `C4,SIM,PLR,RET,ARG` |
| Detección de IA | Heurísticas propias y clasificador scikit-learn opcional | Indicadores `AI000`-`AI009`: densidad de docstrings, longitud y uniformidad de nombres, longitud de docstrings, densidad de control y structurally similar patterns. ML: TF-IDF de caracteres (3-5) más características estructurales; entrenamiento con Regresión Logística, SVM lineal o Random Forest. Sin modelo validado no se muestra clasificación, solo `model_status` y `warning` |

La estimación de IA usa `indicios` / `sin_indicios` / `insuficiente` y nunca usa `severity` para afirmar autoría.

## 4. Cobertura automática que ya existe

No es necesario repetir estas comprobaciones a nivel de unidad; los casos manuales se centran en el recorrido completo por navegador y en la presentación visual.

| Archivo | Pruebas | Cubre |
| --- | --- | --- |
| `tests/test_file_manager.py` | 11 | Editor válido/vacío/demasiado grande/con error de sintaxis, codificación no UTF-8, ZIP válido, ZIP con ruta manipulada, ZIP sin Python, directorios ignorados, subidas mixtas y rutas lógicas duplicadas |
| `tests/test_error_detection.py` | 4 | `F821`, `F401`, error de sintaxis con línea y `eval` con Bandit |
| `tests/test_bad_practices.py` | 5 | `BP001`, `RADON001`/`BP004`, `BP006` con lista de nombres permitidos, `BP007` en funciones y subestructuras |
| `tests/test_ai_detection.py` | 6 | Diferencias de características, sin modelo, con modelo simulado, entrada vacía, entrada no analizable e indicadores de control/docstrings |
| `tests/test_analyzer.py` | 4 | Tres módulos juntos, módulos independientes, no ejecución del código y progreso por módulo |
| `tests/test_reports.py` | 5 | Deduplicación de hallazgos, filtros combinados, resumen de severidades, JSON y CSV |
| `tests/test_ml.py` | 4 | Tres clasificadores, validación de procedencia del dataset, metadata inválida y estado del estimador |
| `tests/test_app.py` | 1 | Renderizado de secciones principales con AppTest |

Total: **40 pruebas automáticas**. Esta guía no las duplica; verifica la experiencia real de usuario.

## 5. Archivos preparados

Todas las rutas son relativas a `E:\PROYECTOS TI\prototipo`.

| Archivo | Uso principal |
| --- | --- |
| `manual_tests/MT-01_codigo_valido.py` | Caso MT-01 |
| `manual_tests/MT-02_error_sintactico.py` | Caso MT-02 |
| `manual_tests/MT-03_errores_estaticos.py` | Caso MT-03 |
| `manual_tests/MT-04_patrones_bandit.py` | Caso MT-04 |
| `manual_tests/MT-05_alta_complejidad.py` | Caso MT-05 |
| `manual_tests/MT-06_funcion_extensa_nomenclatura.py` | Caso MT-06 |
| `manual_tests/MT-07_codigo_mixto.py` | Casos MT-07 y MT-16 |
| `manual_tests/MT-08_no_ejecutar.py` | Caso MT-10 |
| `manual_tests/proyecto_ejemplo.zip` | Caso MT-08 |
| `manual_tests/invalid/MT-09_codigo_vacio.py` | Caso MT-09 |
| `manual_tests/invalid/MT-10_no_python.txt` | Caso MT-11 |
| `manual_tests/invalid/MT-11_codificacion_no_utf8.py` | Caso MT-12 |
| `manual_tests/invalid/MT-12_archivo_muy_grande.py` | Caso MT-13 |
| `manual_tests/invalid/MT-13_zip_ruta_manipulada.zip` | Caso MT-14 |
| `manual_tests/invalid/MT-14_zip_sin_python.zip` | Caso MT-15 |
| `manual_tests/generar_artefactos.py` | Regenera vacío, no UTF-8, grande y los ZIP |
| `manual_tests/ruff.toml` | Excluye los fixtures de `ruff check .`; no cambia la aplicación |

Los fixtures con errores sintácticos y codificación no UTF-8 son deliberadamente inválidos: no los incluyas en `compileall` ni los importes. La verificación de compilación del proyecto se mantiene con `python -m compileall -q app.py core modules services ml tests`.

## 6. Casos de prueba

### MT-01 — Código válido

- **Objetivo:** comprobar el flujo normal con código Python correcto.
- **Entrada:** `manual_tests/MT-01_codigo_valido.py`.
- **Procedimiento:** en «Modalidad de entrada» elige «Editor»; pega el contenido del archivo; deja activo «Ejecutar los tres análisis»; pulsa «Analizar código fuente».
- **Resultado esperado:** el análisis termina sin mensajes de error de entrada; no aparecen hallazgos de error ni de severidad alta/crítica. Pueden aparecer indicadores informativos de IA por el uso de docstrings.
- **Comportamiento que debe observarse:** el estado muestra «Análisis finalizado»; las cuatro pestañas están disponibles; «Detección de IA» muestra una explicación y el aviso de que no hay modelo entrenado.
- **Registro:** `[ ]` Pendiente · Fecha: ____ · Resultado real: ____ · Observaciones: ____

### MT-02 — Error sintáctico

- **Objetivo:** verificar que un error de sintaxis se informa con línea sin romper la interfaz.
- **Entrada:** `manual_tests/MT-02_error_sintactico.py`.
- **Procedimiento:** pega el contenido en el editor; analiza con los tres módulos.
- **Resultado esperado:** aparece un hallazgo `AST001` o `E999` asociado a la línea 1; la pestaña «Errores del código» lo muestra.
- **Comportamiento que debe observarse:** no se muestra una excepción técnica; el resto de módulos pueden seguir produciendo hallazgos o indicar información insuficiente.
- **Registro:** `[ ]` Pendiente · Fecha: ____ · Resultado real: ____ · Observaciones: ____

### MT-03 — Variable no definida e importación no utilizada

- **Objetivo:** comprobar reglas `F` de Ruff y su presentación por severidad.
- **Entrada:** `manual_tests/MT-03_errores_estaticos.py`.
- **Procedimiento:** pega el contenido en el editor; analiza solo el módulo «Errores del código» si quieres aislar el caso.
- **Resultado esperado:** `F821` para `resultado` con severidad alta y `F401` para `os` con severidad media.
- **Comportamiento que debe observarse:** en el resumen, `high` se muestra con color rojo e icono de advertencia; `medium` con color naranja. El filtro «Severidad» permite aislar cada uno.
- **Registro:** `[ ]` Pendiente · Fecha: ____ · Resultado real: ____ · Observaciones: ____

### MT-04 — Patrones detectables por Bandit

- **Objetivo:** verificar reglas de seguridad y la severidad crítica.
- **Entrada:** `manual_tests/MT-04_patrones_bandit.py`.
- **Procedimiento:** pega el contenido en el editor; analiza con los tres módulos.
- **Resultado esperado:** hallazgos `B307` (`eval`), `B602` (`shell=True`) y `B301` (`pickle.loads`) con severidad `critical`; `B303` (`md5`) con severidad media.
- **Comportamiento que debe observarse:** en «Errores del código» los críticos aparecen con color rojo e icono; la descripción incluye recomendación y evidencia.
- **Registro:** `[ ]` Pendiente · Fecha: ____ · Resultado real: ____ · Observaciones: ____

### MT-05 — Alta complejidad ciclomática

- **Objetivo:** comprobar Radon y la regla propia de ramas excesivas.
- **Entrada:** `manual_tests/MT-05_alta_complejidad.py`.
- **Procedimiento:** pega el contenido en el editor; analiza solo «Malas prácticas de programación».
- **Resultado esperado:** `RADON001` y/o `BP004` para `clasificar`; la complejidad esperada supera el umbral de 10. Pueden aparecer reglas `PLR` de Ruff.
- **Comportamiento que debe observarse:** la pestaña «Malas prácticas» muestra la función y una recomendación para separar responsabilidades.
- **Registro:** `[ ]` Pendiente · Fecha: ____ · Resultado real: ____ · Observaciones: ____

### MT-06 — Función extensa y nomenclatura

- **Objetivo:** verificar `BP001`, `BP005` y `BP006`.
- **Entrada:** `manual_tests/MT-06_funcion_extensa_nomenclatura.py`.
- **Procedimiento:** pega el contenido en el editor; analiza solo «Malas prácticas de programación».
- **Resultado esperado:** `BP001` para `fx` (más de 50 líneas), `BP005` por el nombre `fx` (menos de tres caracteres) y `BP006` por la variable `q`.
- **Comportamiento que debe observarse:** los hallazgos de nomenclatura son de severidad baja y aparecen con color amarillo; `BP001` usa severidad media.
- **Registro:** `[ ]` Pendiente · Fecha: ____ · Resultado real: ____ · Observaciones: ____

### MT-07 — Código mixto

- **Objetivo:** comprobar que varios módulos producen hallazgos en una sola ejecución.
- **Entrada:** `manual_tests/MT-07_codigo_mixto.py`.
- **Procedimiento:** pega el contenido en el editor; deja activos los tres módulos; analiza.
- **Resultado esperado:** hallazgos de error (`F401`, `F821`, `B307`), de malas prácticas (`RADON001`/`BP004`, `BP006`, posiblemente `BP001`) e indicadores de IA en la pestaña correspondiente.
- **Comportamiento que debe observarse:** el resumen agrupa hallazgos por módulo; el explorador permite filtrar por «Módulo» y ver cada conjunto por separado.
- **Registro:** `[ ]` Pendiente · Fecha: ____ · Resultado real: ____ · Observaciones: ____

### MT-08 — Proyecto ZIP con subdirectorios

- **Objetivo:** verificar lectura entrada por entrada, filtrado de directorios ignorados y rutas lógicas.
- **Entrada:** `manual_tests/proyecto_ejemplo.zip`.
- **Procedimiento:** cambia a «Modalidad de entrada» → «Archivos»; sube el ZIP; abre «Archivos detectados (3)»; analiza con los tres módulos.
- **Resultado esperado:** solo se listan `proyecto/app/main.py`, `proyecto/app/utils.py` y `proyecto/tests/test_demo.py`. Se ignoran `.git`, `.venv`, `venv`, `__pycache__`, `site-packages`, `node_modules`, `dist`, `build` y `notas.txt`.
- **Comportamiento que debe observarse:** la tabla «Archivos detectados» muestra la columna «Ruta lógica» con las rutas completas; el resumen indica tres archivos.
- **Registro:** `[ ]` Pendiente · Fecha: ____ · Resultado real: ____ · Observaciones: ____

### MT-09 — Código vacío

- **Objetivo:** comprobar el rechazo de entrada vacía en el editor.
- **Entrada:** `manual_tests/invalid/MT-09_codigo_vacio.py` (0 bytes).
- **Procedimiento:** elige «Editor»; deja el área de texto vacía; observa el botón de análisis. Después pega el archivo vacío y observa de nuevo.
- **Resultado esperado:** con el editor vacío, «Analizar código fuente» está deshabilitado; no aparece un error técnico.
- **Comportamiento que debe observarse:** el mensaje inferior indica que seleccione módulos y pulse analizar, o no se muestra resultado nuevo.
- **Registro:** `[ ]` Pendiente · Fecha: ____ · Resultado real: ____ · Observaciones: ____

### MT-10 — El código cargado no se ejecuta

- **Objetivo:** confirmar que el análisis es estático y que el código del usuario no produce efectos ni excepciones en la aplicación.
- **Entrada:** `manual_tests/MT-08_no_ejecutar.py`.
- **Procedimiento:** comprueba antes que no existe `marcador_no_ejecutar.txt` en la raíz del proyecto; pega el contenido en el editor; analiza con los tres módulos; busca el archivo marcador en la raíz y revisa la consola de Streamlit.
- **Resultado esperado:** el análisis termina normalmente; no aparece `RuntimeError`, no se imprime `ESTE CÓDIGO SE EJECUTÓ` en la consola y no se crea `marcador_no_ejecutar.txt` en la raíz.
- **Comportamiento que debe observarse:** solo hallazgos estáticos; la barra lateral recuerda que el código no se ejecuta ni se envía a servicios externos.
- **Registro:** `[ ]` Pendiente · Fecha: ____ · Resultado real: ____ · Observaciones: ____

### MT-11 — Archivo no Python

- **Objetivo:** verificar el filtro de tipo en la carga de archivos.
- **Entrada:** `manual_tests/invalid/MT-10_no_python.txt`.
- **Procedimiento:** en «Archivos», abre el selector y comprueba que el archivo no aparece como candidato; si el sistema operativo permite forzar la selección, inténtalo.
- **Resultado esperado:** el selector admite solo `.py` y `.zip`; si se forcejea, la aplicación muestra un mensaje de validación en español, no una excepción.
- **Comportamiento que debe observarse:** no se añade el archivo a «Archivos detectados»; el botón sigue deshabilitado si no hay otra entrada válida.
- **Registro:** `[ ]` Pendiente · Fecha: ____ · Resultado real: ____ · Observaciones: ____

### MT-12 — Codificación no UTF-8

- **Objetivo:** comprobar el rechazo de archivos con codificación no soportada.
- **Entrada:** `manual_tests/invalid/MT-11_codificacion_no_utf8.py`.
- **Procedimiento:** en «Archivos», sube el archivo; observa el mensaje bajo el cargador.
- **Resultado esperado:** mensaje de validación en español indicando que el archivo no puede decodificarse como UTF-8; no se crea lista de archivos detectados.
- **Comportamiento que debe observarse:** `st.error` con texto comprensible; no se muestra traceback al usuario.
- **Registro:** `[ ]` Pendiente · Fecha: ____ · Resultado real: ____ · Observaciones: ____

### MT-13 — Archivo demasiado grande

- **Objetivo:** verificar el límite de 256 KB por archivo.
- **Entrada:** `manual_tests/invalid/MT-12_archivo_muy_grande.py` (270000 bytes).
- **Procedimiento:** en «Archivos», sube el archivo; observa el mensaje de validación.
- **Resultado esperado:** rechazo con mensaje que menciona el límite de 256 KB.
- **Comportamiento que debe observarse:** no se analiza el archivo; no se congela la interfaz.
- **Registro:** `[ ]` Pendiente · Fecha: ____ · Resultado real: ____ · Observaciones: ____

### MT-14 — ZIP con ruta manipulada

- **Objetivo:** comprobar la validación de rutas dentro de ZIP.
- **Entrada:** `manual_tests/invalid/MT-13_zip_ruta_manipulada.zip` (contiene `../evil.py`).
- **Procedimiento:** en «Archivos», sube el ZIP; observa el mensaje de validación.
- **Resultado esperado:** rechazo por ruta no segura; no se listan archivos detectados.
- **Comportamiento que debe observarse:** mensaje en español; no se crea ningún archivo fuera del directorio temporal.
- **Registro:** `[ ]` Pendiente · Fecha: ____ · Resultado real: ____ · Observaciones: ____

### MT-15 — ZIP sin archivos Python

- **Objetivo:** comprobar el comportamiento de un ZIP válido pero sin código Python.
- **Entrada:** `manual_tests/invalid/MT-14_zip_sin_python.zip`.
- **Procedimiento:** en «Archivos», sube el ZIP; observa la lista de archivos detectados y el botón de análisis.
- **Resultado esperado:** no hay archivos Python; «Analizar código fuente» permanece deshabilitado.
- **Comportamiento que debe observarse:** no se muestra error de validación; simplemente no hay fuentes que analizar.
- **Registro:** `[ ]` Pendiente · Fecha: ____ · Resultado real: ____ · Observaciones: ____

### MT-16 — Filtros, deduplicación e informes

- **Objetivo:** verificar el explorador de hallazgos y las descargas.
- **Entrada:** resultados del caso MT-07.
- **Procedimiento:** en «Resumen general», prueba los filtros «Módulo», «Archivo», «Severidad» y «Categoría»; combina «Módulo = Errores del código» con «Severidad = critical»; pulsa «Descargar informe JSON» y «Descargar informe CSV».
- **Resultado esperado:** la tabla se reduce a los hallazgos que cumplen todos los filtros; los archivos descargados se llaman `informe_auditoria_AAAAMMDD_HHMMSS.json` y `.csv` y contienen metadatos, recomendaciones y las columnas del hallazgo.
- **Comportamiento que debe observarse:** si no quedan hallazgos aparece «No se encontraron hallazgos con los filtros aplicados»; la descarga CSV se abre correctamente con Excel o editor de texto.
- **Registro:** `[ ]` Pendiente · Fecha: ____ · Resultado real: ____ · Observaciones: ____

### MT-17 — Módulos independientes

- **Objetivo:** comprobar la selección individual de motores.
- **Entrada:** `manual_tests/MT-07_codigo_mixto.py`.
- **Procedimiento:** desactiva «Ejecutar los tres análisis»; en «Seleccione los análisis» deja marcado solo «Errores del código»; analiza.
- **Resultado esperado:** solo aparecen hallazgos del módulo de errores; la pestaña «Detección de IA» muestra «Este análisis no fue seleccionado.»
- **Comportamiento que debe observarse:** el resumen de módulos enumera solamente el motor seleccionado; el progreso muestra una sola línea de ejecución.
- **Registro:** `[ ]` Pendiente · Fecha: ____ · Resultado real: ____ · Observaciones: ____

## 7. Revisión visual

### MT-18 — Escritorio

- **Objetivo:** revisar jerarquía, legibilidad y ausencia de desbordamientos.
- **Procedimiento:** abre la app a 1280×800 y 1920×1080; ejecuta MT-07; recorre las cuatro pestañas y los filtros.
- **Resultado esperado:** título, barra lateral, tres tarjetas de cabecera, formulario y resultados visibles sin desplazamiento horizontal de página.
- **Comportamiento que debe observarse:** colores de severidad coherentes (`critical`/`high` rojo con icono, `medium` naranja, `low` amarillo, `info` azul); editor en fuente monoespaciada; tablas con encabezados legibles; textos siempre en español.
- **Registro:** `[ ]` Pendiente · Resolución: ____ · Observaciones: ____

### MT-19 — Dispositivo móvil

- **Objetivo:** revisar la adaptación con contenedores nativos responsivos.
- **Procedimiento:** en Chrome/Edge abre Herramientas de desarrollo → barra de dispositivos; prueba 390×844 y 360×800; repite MT-07 y MT-16; rota a horizontal si procede.
- **Resultado esperado:** las tarjetas de la cabecera se apilan; los filtros se envuelven en varias filas; los botones conservan su etiqueta y área táctil; las tablas se desplazan dentro de su contenedor sin romper la página.
- **Comportamiento que debe observarse:** menú lateral accesible; pestañas utilizables; sin texto cortado ni superposición de widgets. Esta comprobación **no puede realizarse desde el entorno de automatización**; debe hacerla una persona en el navegador.
- **Registro:** `[ ]` Pendiente · Dispositivo/ancho: ____ · Observaciones: ____

## 8. Funcionalidades no implementadas o no verificables aquí

- **Clasificador IA no disponible:** no hay dataset etiquetado en `data/` ni modelo entrenado en `models/`. No se debe esperar una predicción de autoría; solo el estado «no disponible» y las heurísticas.
- **Sin resaltado de sintaxis:** el editor es monoespaciado, pero no resalta tokens; no es una funcionalidad implementada.
- **Informes no persistidos automáticamente:** los botones descargan los archivos; no aparecen solos en `reports/`.
- **Sin errores de ejecución ni depuración dinámica:** el análisis es estático; no detecta fallos que solo aparecen al ejecutar el programa.
- **Sin autenticación, base de datos ni despliegue:** están fuera de la etapa actual del prototipo.
- **Sin verificación visual real en móvil desde este entorno:** la API de agente de Streamlit inspecciona widgets y texto, no CSS responsive; MT-19 requiere revisión humana.
- **Sin llamadas a servicios externos de IA:** las explicaciones son propias, no generadas por un modelo remoto.

## 9. Plantilla de registro

| ID | Fecha | Resultado real | Observaciones |
| --- | --- | --- | --- |
| MT-01 | | | |
| MT-02 | | | |
| MT-03 | | | |
| MT-04 | | | |
| MT-05 | | | |
| MT-06 | | | |
| MT-07 | | | |
| MT-08 | | | |
| MT-09 | | | |
| MT-10 | | | |
| MT-11 | | | |
| MT-12 | | | |
| MT-13 | | | |
| MT-14 | | | |
| MT-15 | | | |
| MT-16 | | | |
| MT-17 | | | |
| MT-18 | | | |
| MT-19 | | | |
