# Despliegue del portal

El portal es la documentación técnica estática del prototipo Streamlit. No sustituye ni modifica `app.py` ni los módulos de análisis: solo presenta la arquitectura, los motores, las reglas, la guía de uso, la validación y las referencias, y ofrece accesos configurables al repositorio y al prototipo.

## Qué se publica

El workflow `.github/workflows/deploy-portal.yml` publica **únicamente** el contenido de `portal/`:

- `index.html`
- `css/styles.css`
- `js/config.js`
- `js/main.js`
- `DEPLOY.md`
- `assets/streamlit_desktop.png`
- `assets/streamlit_mobile.png`

El código Python del prototipo (`app.py`, `core/`, `modules/`, `services/`, `ml/`, `models/`, `tests/`, `manual_tests/`) queda fuera del artefacto de GitHub Pages. El workflow no ejecuta Streamlit ni instala dependencias del prototipo.

## Configuración centralizada

Todas las URLs del proyecto se leen desde un único archivo:

```js
window.PORTAL_CONFIG = Object.freeze({
  streamlitUrl: "<URL pública real del prototipo>",
  repositoryUrl: "<URL pública real del repositorio>",
  documentationUrl: "<URL pública real del portal>"
});
```

No es necesario repetir esas direcciones en `index.html`, hojas de estilo ni capturas. Los enlaces del portal usan atributos `data-config-link` y los botones usan `data-launch`; `js/main.js` resuelve ambos a partir de `PORTAL_CONFIG`.

Solo se aceptan direcciones `http` o `https`. Si `streamlitUrl` está vacía o no es válida, los botones de prototipo permanecen desactivados y el estado lo indica. Las capturas incluidas fueron obtenidas de la URL pública real del prototipo durante la preparación del documento; no son montajes.

## Activar GitHub Pages desde la configuración del repositorio

1. Entra en la configuración del repositorio indicada en `PORTAL_CONFIG.repositoryUrl`.
2. En **Build and deployment**, dentro de **Source**, selecciona **GitHub Actions**.
3. No selecciones **Deploy from a branch**: el sitio se genera con el workflow, no desde una rama.
4. Si aparece la opción **Enforce HTTPS**, dejarla activada cuando el dominio `*.github.io` esté disponible.

## Publicar

1. Confirma que la rama sea `main`.
2. Haz commit y push de los cambios en `portal/` o en el workflow.
3. Abre la pestaña **Actions** del repositorio y espera el trabajo **Desplegar portal**.
4. Al terminar, el resumen del deployment muestra la URL pública del portal, que también está centralizada en `PORTAL_CONFIG.documentationUrl`.
5. Si necesitas republicar sin cambiar archivos, ejecuta el workflow manualmente con **Run workflow**.

El workflow se dispara solo cuando cambian archivos bajo `portal/` o el propio `.github/workflows/deploy-portal.yml`.

## Comprobación rápida después de publicar

- La portada carga con el título «Laboratorio de análisis automatizado de código Python».
- El índice lateral marca la sección activa y los enlaces llevan a los 16 capítulos.
- Tras configurar la URL real, el estado indica «Enlace listo» y cada botón abre el prototipo en una pestaña nueva.
- Los enlaces de repositorio y documentación se resuelven desde `config.js`, no desde texto duplicado.
- En el código fuente de la página no aparecen rutas como `/app.py`, `/core/` ni `/modules/`.

## Solución de problemas

| Síntoma | Comprobación |
| --- | --- |
| La URL del portal devuelve 404 | En Settings → Pages, **Source** debe ser **GitHub Actions**. Revisa que el workflow termine en verde. |
| El workflow no se ejecuta | Los cambios deben estar en `main` y dentro de `portal/` o del propio workflow. También puedes usar **Run workflow**. |
| El botón sigue desactivado | Abre `portal/js/config.js` en la URL publicada y confirma que `streamlitUrl` contiene la dirección definitiva. |
| El botón se abre pero la app no carga | La URL de Streamlit debe ser pública y aceptar `http` o `https`; este portal no despliega el prototipo. |
| El sitio muestra estilos sin aplicar | Confirma que `css/styles.css`, `js/main.js` y `assets/` estén incluidos dentro de `portal/` y que el workflow use `path: portal`. |

## Relación con el prototipo

Este portal es estático y no modifica `app.py` ni ningún módulo de análisis. La guía de pruebas manuales del prototipo permanece en `MANUAL_TESTING.md` en el repositorio, fuera del sitio publicado.
