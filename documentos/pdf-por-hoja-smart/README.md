# PDF por Hoja Smart

- Actualizado: el 2026-12-02 22:07
- Rol de ejecución: Implementación de detector OCR para libros Smart en PDF
- Autor: Jeff (asistenta IA del Sr. Wolfan)

Proyecto local en Python para dividir PDFs escaneados de libros de inglés **Smart** hoja por hoja, detectando automáticamente si el número de página impreso está en la esquina **inferior izquierda** o **inferior derecha**, enderezando hojas giradas y nombrando cada archivo PDF con el número real de la página del libro.

El detector actual usa **Windows OCR nativo** (`en-US`) + `Pillow` + `pypdf`, encapsulado detrás de un contrato común (`DetectorNumeroSmart`) en `pdf_por_hoja_smart/motores/`.

## Estructura

- `dividir_smart.py`: punto de entrada por línea de comandos.
- `pdf_por_hoja_smart/contratos.py`: DTOs y protocolo `DetectorNumeroSmart`.
- `pdf_por_hoja_smart/servicio.py`: orquestación, enderezado, manejo de duplicados/respaldos y generación de `indice.csv`.
- `pdf_por_hoja_smart/motores/`: detectores OCR (`windows_ocr_smart.py` actualmente).
- `entrada/` y `salida/`: carpetas de trabajo local (ignoradas en Git).
- `tests/`: pruebas unitarias con `unittest`.

## Uso básico

Para procesar los PDFs en `entrada/` o en la carpeta de entrada de `pdf-por-hoja`:

```powershell
python dividir_smart.py
python dividir_smart.py "..\pdf-por-hoja\entrada"
```

Opciones útiles:

- `--salida salida`: carpeta raíz de salida (por defecto `salida`).
- `--lado auto`: esquina donde buscar el número (`auto`, `izquierda`, `derecha`).
- `--sin-enderezar`: conserva sin girar las hojas horizontales.
- `--estampar`: además de nombrar el archivo, estampa una etiqueta `Pág. N` arriba.
- `--progreso barra`: `barra`, `texto` o `silencio`.

## Pruebas

```powershell
python -m unittest discover -s tests -v
```
