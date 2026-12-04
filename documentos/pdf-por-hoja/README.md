# PDF por Hoja

- Actualizado: el 2026-12-02 21:52
- Rol de ejecución: Implementación de proyecto Python modular para división y numeración de PDFs
- Autor: Jeff (asistenta IA del Sr. Wolfan)

Proyecto local en Python para dividir archivos `.pdf` en un archivo independiente por cada hoja, estampando el número de página visible sobre cada hoja y organizando las salidas en una subcarpeta por documento.

El motor actual usa `pypdf` y `reportlab`, encapsulado detrás de un contrato común (`MotorDivisionPdf`) dentro de `pdf_por_hoja/motores/`. Así puedes incorporar otro motor en el futuro (por ejemplo `pymupdf`) sin cambiar la CLI ni el servicio.

## Estructura

- `dividir.py`: punto de entrada por línea de comandos.
- `pdf_por_hoja/contratos.py`: DTOs (`OpcionesDivision`, `ResultadoArchivoPdf`, `ResultadoLotePdf`) y protocolo `MotorDivisionPdf`.
- `pdf_por_hoja/servicio.py`: validación de rutas (archivo único o carpeta completa) y orquestación por subcarpeta.
- `pdf_por_hoja/motores/`: implementaciones de motores PDF (`pypdf_local.py` actualmente).
- `entrada/` y `salida/`: carpetas de trabajo local (ignoradas en Git).
- `tests/`: pruebas unitarias con `unittest`.

## Requisitos verificados en este equipo

- `Python 3.15.0`
- `pypdf 7.2.0`
- `reportlab 5.1.3` (y `pillow 13.0.0`)

Si prefieres aislar las dependencias dentro de la carpeta del proyecto con un entorno virtual propio:

```powershell
python -m venv .venv
./.venv/Scripts/python.exe -m pip install -r requirements.txt
```

## Uso básico

Para dividir y numerar **todos los PDFs que estén en `entrada/`** y guardar cada uno en su subcarpeta dentro de `salida/`:

```powershell
python dividir.py
```

Para procesar un PDF específico y elegir esquina o formato del número:

```powershell
python dividir.py "entrada\Class 17.pdf" --posicion inferior-derecha --formato "Página {n} de {total}"
```

Opciones útiles:

- `entrada`: ruta a un archivo `.pdf` o a una carpeta (por defecto `entrada`).
- `--salida salida`: carpeta raíz donde se crea una subcarpeta por cada PDF procesado (por defecto `salida`).
- `--posicion inferior-derecha`: ubicación de la etiqueta (`inferior-derecha`, `inferior-centro`, `inferior-izquierda`, `superior-derecha`, `superior-izquierda`).
- `--formato "Página {n} de {total}"`: plantilla del texto estampado usando `{n}` y `{total}` (por ejemplo `"{n}"` o `"Hoja {n}"`).
- `--sin-numero`: divide las hojas sin dibujar el número visible en la página.
- `--motor pypdf`: selecciona el motor registrado en `pdf_por_hoja/motores/`.
- `--progreso barra`: muestra una barra de avance (`barra` por defecto, `texto` o `silencio`).

## Cómo agregar otro motor en el futuro

1. Crea un módulo nuevo en `pdf_por_hoja/motores/` que implemente `MotorDivisionPdf` (método `dividir`).
2. Regístralo en `MOTORES_DISPONIBLES` dentro de `pdf_por_hoja/motores/__init__.py`.
3. Ejecuta con `--motor <nuevo_motor>`.

## Pruebas

```powershell
python -m unittest discover -s tests -v
```
