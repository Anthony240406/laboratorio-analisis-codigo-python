# Despliegue del portal

El portal es una extensión visual de la consola de auditoría: mantiene la paleta azul oscuro, los paneles claros y el lenguaje de severidad de `DESIGN.md`. No sustituye ni modifica el prototipo Streamlit; solo lo presenta y, cuando exista una URL pública, ofrece el acceso.

## Qué se publica

El workflow `.github/workflows/deploy-portal.yml` publica **únicamente** el contenido de `portal/`:

- `index.html`
- `css/styles.css`
- `js/config.js`
- `js/main.js`
- `DEPLOY.md`

El código Python del prototipo (`app.py`, `core/`, `modules/`, `services/`, `ml/`, `models/`, `tests/`, `manual_tests/`) queda fuera del artefacto de GitHub Pages. El workflow no ejecuta Streamlit ni instala dependencias del prototipo.

## Configurar la URL del prototipo

La dirección pública de Streamlit se centraliza en un solo archivo:

```js
// portal/js/config.js
window.PORTAL_CONFIG = Object.freeze({
  streamlitUrl: ""
});
```

Mientras el valor sea una cadena vacía, los botones «Abrir prototipo» permanecen desactivados y el estado muestra «URL pendiente».

Para activarlos:

1. Despliega el prototipo Streamlit por separado y obtén su URL pública, por ejemplo `https://<tu-app>.streamlit.app`.
2. Edita `portal/js/config.js` y sustituye `""` por esa URL.
3. Guarda y envía el cambio a `main`.

Solo se aceptan URLs `http` o `https`. Si el valor contiene otro protocolo o no puede analizarse, el portal mantiene el botón desactivado y muestra un mensaje de configuración.

## Activar GitHub Pages desde la configuración del repositorio

1. Entra en `https://github.com/anthony240406/laboratorio-analisis-codigo-python/settings/pages`.
2. En **Build and deployment**, dentro de **Source**, selecciona **GitHub Actions**.
3. No selecciones **Deploy from a branch**: el sitio se genera con el workflow, no desde una rama.
4. Si aparece la opción **Enforce HTTPS**, dejarla activada cuando el dominio `*.github.io` esté disponible.

## Publicar

1. Confirma que la rama sea `main`.
2. Haz commit y push de los cambios en `portal/` o en el workflow.
3. Abre la pestaña **Actions** del repositorio y espera el trabajo **Desplegar portal**.
4. Al terminar, el resumen del deployment muestra la URL pública del portal, normalmente `https://anthony240406.github.io/laboratorio-analisis-codigo-python/`.
5. Si necesitas republicar sin cambiar archivos, ejecuta el workflow manualmente con **Run workflow**.

El workflow se dispara solo cuando cambian archivos bajo `portal/` o el propio `.github/workflows/deploy-portal.yml`.

## Comprobación rápida después de publicar

- La portada carga con el título «Auditoría estática de código Python, sin ejecutar una sola línea.»
- Con `streamlitUrl: ""`, los botones están desactivados y el estado indica «URL pendiente».
- Tras configurar la URL y republicar, el estado indica «Enlace listo» y el botón abre el prototipo en una pestaña nueva.
- En el código fuente de la página no aparecen rutas como `/app.py`, `/core/` ni `/modules/`.

## Solución de problemas

| Síntoma | Comprobación |
| --- | --- |
| La URL del portal devuelve 404 | En Settings → Pages, **Source** debe ser **GitHub Actions**. Revisa que el workflow termine en verde. |
| El workflow no se ejecuta | Los cambios deben estar en `main` y dentro de `portal/` o del propio workflow. También puedes usar **Run workflow**. |
| El botón sigue desactivado | Abre `portal/js/config.js` en la URL publicada y confirma que `streamlitUrl` contiene la dirección definitiva. |
| El botón se abre pero la app no carga | La URL de Streamlit debe ser pública y aceptar `http` o `https`; este portal no despliega el prototipo. |
| El sitio muestra estilos sin aplicar | Confirma que `css/styles.css` y `js/main.js` estén incluidos dentro de `portal/` y que el workflow use `path: portal`. |

## Relación con el prototipo

Este portal es estático y no modifica `app.py` ni ningún módulo de análisis. La guía de pruebas manuales del prototipo permanece en `MANUAL_TESTING.md` en el repositorio, fuera del sitio publicado.
