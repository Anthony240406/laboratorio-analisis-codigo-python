# DESIGN

## World

Consola de auditoría: fondo azul oscuro, paneles claros de trabajo, acento azul medio y señales de severidad. No es una página comercial.

## Tokens

- Fondo: `#0B1B33`; superficie: `#FFFFFF`; superficie secundaria: `#E9F0FA`.
- Texto: `#102A43`; texto sobre fondo oscuro: `#F5F9FF`; acento: `#2563EB`; acento suave: `#60A5FA`.
- Severidad: crítico `#7F1D1D`, alto `#DC2626`, medio `#EA580C`, bajo `#CA8A04`, informativo `#2563EB`.
- Tipografía: pila del sistema sans para interfaz; monospace para código y evidencias.
- Bordes 8–12 px; sombras con desplazamiento y desenfoque suaves; una sola jerarquía de espaciado.

## Rules

- Una acción principal por vista ("Analizar código fuente").
- Tarjetas solo cuando agrupan información distinta; sin tarjetas anidadas.
- Estados de carga, error, vacío y validación sempre explícitos.
- Tablas densas y filtrables para hallazgos; la explicación detallada se muestra bajo selección.
- Sin gradientes decorativos ni texto en mayúsculas persistente.
