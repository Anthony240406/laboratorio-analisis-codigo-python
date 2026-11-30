# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Estudiantes y docentes de un laboratorio universitario que necesitan auditar código Python fuente sin ejecutarlo.

## Product Purpose

Analizar código Python pegado o cargado y devolver hallazgos de indicios de IA, errores estáticos y malas prácticas, con recomendaciones e informes descargables.

## Positioning

Tres motores estáticos integrados en una sola herramienta local; ningún código del usuario se ejecuta ni se envía a servicios externos.

## Operating Context

Prototipo local Streamlit en navegador, uso por escritorio y móvil, entradas individuales/múltiples/ZIP, resultados filtrables y reportes JSON/CSV.

## Capabilities and Constraints

Solo análisis estático. Sin autenticación, base de datos ni despliegue. Sin dataset etiquetado real: el clasificador ML permanece no disponible y no se inventan probabilidades. Sin datos sintéticos de entrenamiento.

## Brand Commitments

Interfaz íntegramente en español. Paleta: azul oscuro, azul medio, blanco y neutros. Herramienta de auditoría, no landing page.

## Evidence on Hand

Especificación del laboratorio y `AGENTS.md`. No existe dataset etiquetado ni modelo entrenado.

## Product Principles

- El código del usuario nunca se ejecuta ni se importa.
- Los hallazgos son explicables y distinguen certeza de potencialidad.
- La detección de IA jamás afirma autoría.
- La interfaz prioriza la comprensión sobre la decoración.
