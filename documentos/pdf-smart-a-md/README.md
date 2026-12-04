# PDF Smart a Markdown (`pdf-smart-a-md`)

- Actualizado: el 2026-12-02 22:35
- Rol de ejecución: Implementación de extracción espacial PDF + Markdown limpio para libros Smart
- Autor: Jeff (asistenta IA del Sr. Wolfan)

Proyecto local en Python que toma PDFs escaneados de libros de inglés **Smart**, detecta automáticamente el número real de página abajo (izquierda o derecha), endereza hojas giradas, atenúa anotaciones a lápiz/trasluz y reconstruye las columnas y jerarquía para generar dos carpetas limpias por cada libro:

```text
salida/
└── Class 17/
    ├── indice.csv
    ├── pdf/
    │   ├── 048.pdf
    │   └── ...
    └── md/
        ├── 048.md
        └── ...
```

## Estructura

- `convertir_smart.py`: punto de entrada por línea de comandos.
- `pdf_smart_a_md/contratos.py`: DTOs y protocolo `MotorSmartMd`.
- `pdf_smart_a_md/markdown_builder.py`: reconstrucción espacial de columnas `(X, Y)`, encabezados, diálogos y depuración de apuntes sobre rayas.
- `pdf_smart_a_md/servicio.py`: orquestación de `pdf/NNN.pdf`, `md/NNN.md` e `indice.csv`.
- `pdf_smart_a_md/motores/windows_ocr_md.py`: motor OCR espacial sobre `Windows.Media.Ocr` + filtro NumPy de grafito + aislamiento ceñido de dígitos.
- `tests/`: pruebas unitarias con `unittest`.

## Uso básico

```powershell
python convertir_smart.py
python convertir_smart.py "..\pdf-por-hoja\entrada"
```

Opciones útiles:

- `--salida salida`: carpeta raíz donde se crea una subcarpeta por libro con `pdf/` y `md/`.
- `--solo-md`: exporta únicamente `md/NNN.md` e `indice.csv`.
- `--lado auto`: `auto` (por defecto), `izquierda` o `derecha`.
- `--sin-enderezar`: no rota automáticamente hojas horizontales.
- `--progreso barra`: `barra`, `texto` o `silencio`.

## Pruebas

```powershell
python -m unittest discover -s tests -v
```
