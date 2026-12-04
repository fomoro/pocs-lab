# `pdf-smart-a-md-v2` · Pipeline Multi-Pasada Local para Libros Smart

- Actualizado: el 2026-12-03 01:30
- Rol de ejecución: Diseño e implementación de software (POC documental multi-pasada)
- Autor: Jeff (asistenta IA del Sr. Wolfan)

Conversor autónomo en Python (`CPU`, cero APIs externas) que procesa libros escaneados de Smart en cuatro pasadas coordinadas para exportar cada hoja en `salida/<Libro>/pdf/NNN.pdf`, `salida/<Libro>/md/NNN.md` e `indice.csv` auditado.

## Arquitectura de 4 pasadas

1. **Pasada 1 (`pasada1_serie_paginas.py`):** enderezado `90°/270°`, aislamiento de pastilla negra con palabra ancla para números de un dígito y reconciliación de progresión aritmética regida por **doble umbral** (`inliers >= max(4, ceil(0.50 * N))` sobre el total `N` del PDF e `inliers / L >= 0.75` sobre las leídas `L`), separando cobertura de exactitud y marcando explícitamente `dudoso_sin_consenso` o `preliminar` (`pre_XX`).
2. **Pasada 2 (`pasada2_geometria_visual.py`):** detección en `NumPy`/`Pillow` de insignias azules de sección, cintas moradas, píldoras naranjas (`PAIR WORK` / `GROUP WORK`), cajas de vocabulario, barras de tabla y matrices regulares de casillas cuadradas `☐` (distinguiendo tinta negra impresa de ejemplo en fila 1 frente a grafito a lápiz).
3. **Pasada 3 (`pasada3_ocr_diferencial.py`):** enmascaramiento previo de píldoras naranjas y exposición nítida `1.5× LANCZOS` sin blanqueo destructivo de ejemplos grises impresos, más filtro de grafito tenue.
4. **Pasada 4 (`pasada4_ensamblador_md.py`):** construcción de Markdown GFM (`# Unit X · Page N`, tablas `☐`, bancos de palabras, fichas repetidas, listas pareadas `1..K` frente a `K+1..2K`, artículos multicolumna y citas `>`).

## Uso

```powershell
python convertir_smart.py entrada --salida salida --progreso texto
python -m unittest discover -s tests -v
```
