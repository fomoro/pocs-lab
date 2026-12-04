# Extracción web

Herramientas en Python para recopilar ofertas de empleo y guardar el texto de páginas web. Playwright renderiza las páginas en Chromium.

## Instalación en Windows

Ejecuta desde la raíz del repositorio con Python 3.10 o posterior. Si ya tienes un entorno virtual, usa el ejecutable de ese entorno.

```powershell
python -m venv .venv
./.venv/Scripts/python.exe -m pip install -r requirements.txt
$env:PLAYWRIGHT_BROWSERS_PATH = Join-Path $PWD '.venv/browsers'
./.venv/Scripts/python.exe -m playwright install chromium
```

En una sesión nueva de PowerShell, define de nuevo `PLAYWRIGHT_BROWSERS_PATH` desde la raíz antes de ejecutar un extractor. En esta carpeta local, Playwright y Chromium ya se instalan en `.venv/`.

## Sitios web

El ejemplo usa Regional de Abogados. El extractor toma las rutas del mapa del sitio cuando está disponible y los enlaces internos de la página inicial. Guarda un inventario con el estado por ruta y un archivo de texto por página activa.

```powershell
Copy-Item extractor_general/urls.ejemplo.json extractor_general/urls.json
./.venv/Scripts/python.exe extractor_general/extraer.py
```

Agrega las direcciones como texto en la lista `urls` de `extractor_general/urls.json`. El extractor deduce del HTML qué sección controla cada enlace interno con ancla, botón o pestaña con `aria-controls` y acordeón nativo `details`. Si al activar el control aparece contenido nuevo, guarda la sección en un TXT enlazado desde la página de origen. Las interacciones que no declaran esa relación en el HTML quedan fuera del descubrimiento automático. Usa `--config` para indicar otro archivo JSON.

Para actualizar solo Regional de Abogados y capturar la sección que se revela con «Contactanos»:

```powershell
./.venv/Scripts/python.exe extractor_general/extraer.py --sitio regionaldeabogados --actualizar
```

`regionaldeabogados/index.txt` referencia `index_secciones/contactanos.txt`, que contiene el texto revelado y los tipos y requisitos de los campos visibles.

El extractor guarda las imágenes visibles de cada página en una carpeta con el mismo nombre base que el TXT. Por ejemplo, las imágenes de `index.txt` quedan en `index/`. Las de `index_secciones/contactanos.txt` quedan en `index_secciones/contactanos/`. El TXT y el inventario referencian los archivos guardados. Se incluyen las imágenes HTML y los fondos CSS con URL que estén visibles en la página o sección al capturarla.

El inventario también registra las imágenes que no se pudieron descargar. Una extracción anterior que solo tenga texto se vuelve a procesar al ejecutar el comando de nuevo.

El inventario `_rutas_activas.json` indica si la extracción terminó y registra por página cuántas interacciones se detectaron y capturaron, cuánto tardaron y cuáles dieron error. El extractor vuelve a intentar los sitios con una extracción incompleta. Usa `--actualizar` para repetir una extracción completa.

## Empleo

Los extractores consultan vacantes de Computrabajo Colombia y El Empleo. Cada script define los términos y el filtro de fecha al comienzo y escribe sus CSV en `ofertas_scraped/`.

```powershell
./.venv/Scripts/python.exe automatizaciones/computrabajo/computrabajo.py
./.venv/Scripts/python.exe automatizaciones/el_empleo/el_empleo.py
```
