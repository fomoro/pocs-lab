# Especificación Consolidada · `pdf-smart-a-md-v2` (Pipeline Multi-Pasada Local)

- Actualizado: el 2026-12-03 01:01
- Rol de ejecución: Consolidación documental y especificación de arquitectura (`refinamiento-multiagente` V7 · Rev. 2 con precisión de referencias, numeración y métricas)
- Autor: Jeff (asistenta IA del Sr. Wolfan)

## 1. Trazabilidad y control de cierre

- **Tema (`<tema>`):** `pdf_smart_a_md`
- **Base evaluada:** `C:\Dev\GitHub\pocs-lab\documentos\pdf-smart-a-md\` (`convertir_smart.py` `3BDFBAE84731`, `contratos.py` `A00C18EC6653`, `markdown_builder.py` `0ABD87AFB2F1`, `servicio.py` `0594728B50AA`, `windows_ocr_md.py` `C2BD826EF8E7`).
- **Mesa de origen (cerrada):** [pdf_smart_a_md_01_refinamiento.md](file:///c:/Dev/GitHub/pocs-lab/documentos/pdf-smart-a-md/auditoria/pdf_smart_a_md_01_refinamiento.md) (Rondas 1, 2 y 3 · modalidad `autorrevisión`).
- **Decisiones confirmadas por el Decisor (Sr. Wolfan, `2026-12-03 00:46` y enmienda `00:56`):**
  - **`D2-01` → Confirmada Opción A:** Pipeline Local de 4 Pasadas autónomo (cero API) + contrato desacoplado opcional para una futura Pasada 5 con LLM.
  - **`D2-02` → Confirmada Opción A:** Plantilla 100% limpia de apuntes manuscritos (`☐` siempre vacías salvo ejemplos impresos de fábrica del libro) y prefijo `pre_XX` para documentos preliminares sin serie numérica arábiga.
  - **Enmienda de validación y reglas (`2026-12-03 00:56`):**
    1. **Patrones de referencia curados contra PDF:** Únicamente [002-1.md](file:///c:/Dev/GitHub/pocs-lab/documentos/pdf-smart-a-md/salida/a2/md-v2/002-1.md) (pág. 38), [010-1.md](file:///c:/Dev/GitHub/pocs-lab/documentos/pdf-smart-a-md/salida/a2/md-v2/010-1.md) (pág. 10) y [011-1.md](file:///c:/Dev/GitHub/pocs-lab/documentos/pdf-smart-a-md/salida/a2/md-v2/011-1.md) (pág. 11) —ya corregidos contra sus escaneos reales— actúan como patrón de verdad (*golden files*). Los otros 170 archivos de `salida/a2/md-v2/` provienen de OCR sin cotejo visual completo y **no** acreditan corrección por sí solos.
    2. **Doble umbral explícito para inferencia de numeración** (denominador sobre total de hojas `N` + consenso sobre leídas `L` + estado dudoso trazable).
    3. **Separación estricta de métricas** (texto, estructura y numeración) distinguiendo evidencia medida en muestra de estimaciones de lote.
- **Alcance de este documento:** Cierre documental de la especificación técnica de `C:\Dev\GitHub\pocs-lab\documentos\pdf-smart-a-md-v2`. La creación e implementación en código de `pdf-smart-a-md-v2` se ejecuta como paso independiente bajo orden del Decisor.

---

## 2. Arquitectura objetivo de `pdf-smart-a-md-v2`

```mermaid
flowchart LR
  In["PDF Escaneado\n(entrada/*.pdf)"] --> P1["Pasada 1 · Serie y Lote\nEnderezado 90/270° + Pastilla\n+ Recta aritmética global (±1/±2)"]
  P1 --> P2["Pasada 2 · Geometría Visual\nCuadros azules [1..12], cintas,\nPAIR WORK, cajas y grillas ☐"]
  P2 --> P3["Pasada 3 · OCR Diferencial\nExp. A: 1.5x Lanczos + Sharpen\nExp. B: Filtro selectivo en rayas"]
  P3 --> P4["Pasada 4 · Ensamblador GFM\n# Unit X · Page N, tablas ☐,\nbancos de palabras y citas >"]
  P4 -. "Opcional (--pulir)" .-> P5["Pasada 5 · Conector Refinador\nProtocolo desacoplado"]
  P4 --> Out["salida/<Libro>/\npdf/NNN.pdf · md/NNN.md\nindice.csv"]
```

### Estructura de módulos del proyecto `pdf-smart-a-md-v2`

- `convertir_smart.py`: interfaz CLI (`entrada`, `--salida`, `--lado`, `--sin-enderezar`, `--solo-md`, `--motor`, `--progreso`).
- `pdf_smart_a_md_v2/contratos.py`:
  - DTOs inmutables (`LineaOcr`, `ZonaVisual`, `CasillaDetectada`, `ResultadoPasadasHoja`, `OpcionesSmartV2`, `ResultadoArchivoSmartV2`, `ResultadoLoteSmartV2`).
  - `ResultadoPasadasHoja` incluye `markdown_directo: str | None = None` para soportar tanto el ensamblador geométrico local como futuros motores/refinadores directos (`H-06`).
  - Protocolos `MotorExtraccionSmart` y `RefinadorMarkdownOpcional`.
- `pdf_smart_a_md_v2/pasadas/`:
  1. `pasada1_serie_paginas.py`: extracción de esquina + aislamiento de pastilla + ajuste de progresión aritmética global (`pagina = a + paso * hoja_pdf` con `paso ∈ {-2, -1, +1, +2}` y `1 ≤ pagina ≤ 400`) regido por **doble condición obligatoria** (`H-05`, `D2-02`):
     - **Denominador y evidencia mínima sobre el total `N` de hojas del PDF:** `I ≥ max(4, ceil(0.50 * N))`, donde `I` (*inliers*) es el número de hojas cuya lectura directa encaja con error `0` en la recta (impide inferir en PDFs cortos de `1–3` hojas o con solo `2–3` lecturas aisladas, y cubre lotes con bordes recortados como `haven't.pdf`).
     - **Consenso sobre las hojas con número leído `L`:** `I / L ≥ 0.75` (impide imponer una serie cuando un PDF agrupa recortes sueltos de distintas unidades).
     - **Acción según resultado:**
       - *Con consenso válido (cumple ambos umbrales):* completa hojas sin lectura (`metodo_numero = serie_inferida`) y corrige *outliers* truncados como `002 → 038` (`metodo_numero = serie_corregida`), conservando `numero_ocr_crudo` para auditoría.
       - *Pliego preliminar sin serie arábiga (`N ≥ 2`, `< 2` lecturas arábigas válidas y presencia de numeración romana / cabeceras introductorias):* asigna `pre_01`, `pre_02`... (`metodo_numero = preliminar`).
       - *Caso dudoso / sin consenso:* **no infiere ni sobrescribe lecturas**; conserva la lectura individual o `sin_numero_XX` y marca `metodo_numero = dudoso_sin_consenso` (si hubo lecturas discordantes) o `sin_lectura`.
  2. `pasada2_geometria_visual.py`: detección en NumPy/Pillow sobre la imagen enderezada de:
     - **Insignias azules de sección** (`B - R > 45`, relación `~1:1` en tercio izquierdo) y **cintas moradas** (`Preview`, `Follow-up`, `Watch the video`).
     - **Píldoras naranjas de dinámica** (`PAIR WORK`, `GROUP WORK`, `CLASS ACTIVITY`) para extraerlas como metadato de actividad y nunca mezclarlas a mitad de oración (`H-03`).
     - **Grillas de casillas cuadradas `☐`** (contornos cuadrados `~16–34 px` alineados en columnas verticales) y **barras de cabecera de tabla / cajas de vocabulario** (`H-01`).
  3. `pasada3_ocr_diferencial.py`: ejecución por lotes sobre `Windows.Media.Ocr`:
     - **Exposición Nítida Principal:** imagen escalada `1.5× LANCZOS` + realce de contraste `1.25` + `SHARPEN`, **sin** el blanqueo global `mn > 180` (eliminando únicamente trasluz extremo `mn > 222` de baja saturación) para conservar intactos los bordes de letras impresas y los ejemplos pedagógicos en gris cursiva (`H-02`).
     - **Filtro selectivo anti-apuntes:** descarta trazos de baja densidad/contraste únicamente cuando caigan sobre zonas de líneas punteadas de respuesta (`........` / `________`) y limpia tokens residuales de rayas (`_lbV`, `[a]..[h]`), manteniendo siempre las casillas detectadas en estado limpio `☐` salvo fila de ejemplo impreso (`H-04`, `D2-02`).
  4. `pasada4_ensamblador_md.py`: construcción del documento siguiendo la gramática canónica de `md-v2`:
     - Cabecera H1 en inglés: `# Unit {U} · Page {P}` (o `# Page {P}` / `# Preliminary · Sheet {N}` si no hay unidad visible), omitiendo sellos externos `Class X` (`H-03`).
     - Secciones principales `## {N}. {TÍTULO}` y subsecciones `### {Letra/N} · {Subtítulo}` o `**Pair work.**`.
     - Reconstrucción de **tablas GFM con `☐`** cruzando las coordenadas `(X, Y)` de las columnas de casillas con sus encabezados superiores y enunciados izquierdos (`002-1.md`, `011-1.md`), y tablas de bancos de palabras / columnas vacías (`010-1.md`).
     - Reconstrucción de artículos multicolumna (2 y 3 columnas) antes de fusionar filas, y formato de diálogos modelo con citas `> **Speaker:** ...` (`H-03`, `H-07`).
- `pdf_smart_a_md_v2/servicio.py`: exportación sin pérdida a `salida/<Libro>/pdf/NNN.pdf`, `salida/<Libro>/md/NNN.md` e `indice.csv` incluyendo `numero_ocr_crudo`, `numero_final` y `metodo_numero` (`tira_invertida`, `pastilla_aislada`, `serie_inferida`, `serie_corregida`, `preliminar`, `dudoso_sin_consenso`, `sin_lectura`) (`H-07`).

---

## 3. Registro de Decisiones de Arquitectura (ADRs)

### ADR-01 · Adopción de Pipeline Multi-Pasada Local con Conector Opcional

- **Estado:** Confirmada (`2026-12-03`, Decisor: Sr. Wolfan — `D2-01: Opción A`).
- **Contexto:** La versión `v1` de una sola pasada degradaba palabras impresas y ejemplos en cursiva gris por aplicar un blanqueo uniforme previo (`mn > 180`), y carecía de detección geométrica para tablas `☐` y cuadros de sección. En la Ronda 3 se comprobó experimentalmente que separar la lectura en pasadas geométricas y de OCR nítido en local elimina la corrupción de palabras en `002.pdf` y `011.pdf` sin requerir GPU ni API paga.
- **Decisión:** Construir `pdf-smart-a-md-v2` con un motor autónomo de **4 pasadas locales** en Python (`Serie del PDF` → `Geometría Visual` → `OCR Diferencial` → `Ensamblador GFM`) y dejar definido un protocolo opcional `RefinadorMarkdownOpcional` (desactivado por defecto) por si en el futuro se desea pulir el ~8–10% semántico restante (subtítulos explicativos de ilustraciones libres).
- **Alternativas descartadas:** 1) Seguir con una sola pasada de `Windows.Media.Ocr` (incapaz de ver `☐` y propensa a dañar ejemplos grises); 2) Depender obligatoriamente de una API Vision LLM para todo el procesamiento base (añade dependencia de red, llaves y costo por libro cuando el 90%+ se resuelve localmente).
- **Consecuencias:** Ejecución 100% local, gratuita y reproducible en `Python 3.15.0` (CPU), preservando desacoplamiento total si luego se conecta un refinador IA.

### ADR-02 · Plantilla Pedagógica Limpia (`☐`) y Numeración `pre_XX` en Pliegos Preliminares

- **Estado:** Confirmada (`2026-12-03`, Decisor: Sr. Wolfan — `D2-02: Opción A`).
- **Contexto:** Los libros escaneados contienen respuestas hechas a mano por alumnos previos (tanto palabras en tablas como chulos a lápiz sobre casillas `True/False`), además de pliegos iniciales como `Classroom Language` sin numeración arábiga estándar.
- **Decisión:** 1) Emitir todas las casillas de ejercicios limpias (`☐`) y tablas de respuesta vacías, conservando únicamente los ejemplos impresos de fábrica del libro; 2) Cuando un PDF completo corresponda a hojas preliminares sin serie arábiga, nombrarlo `pre_01`, `pre_02`... en lugar de mezclar `sin_numero` con errores falsos.
- **Alternativas descartadas:** Transcribir chulos manuscritos como `☒` (contamina el material de estudio con respuestas ajenas, a menudo incorrectas).
- **Consecuencias:** Todos los `.md` generados sirven directamente como material limpio de estudio y práctica.

---

## 4. Verificación de cierre por ID (Matriz de trazabilidad)

| ID de la mesa | Resolución | Sección donde queda incorporado en este consolidado | Criterio determinista de validación al implementar `v2` |
| :--- | :--- | :--- | :--- |
| **H-01** | Cerrado (vía Pasadas 2, 3 y 4 + ADR-01) | §2 (`pasada2`, `pasada4`), §3 (`ADR-01`) y §5 | `038` (`002.pdf`) produce matriz `9 × 3` (**27 casillas `☐`**) + tabla `1–3` frente a `4–6`; `011` produce matriz `10 × 2` de casillas. |
| **H-02** | Cerrado | §2 (`pasada3_ocr_diferencial.py`) y §5 | Conserva todos los ejemplos impresos en gris: *How much is the rent?* (`038`), *skills / family gatherings* (`010`) y *Nami / Syria / used to play soccer* + fila 1 *Joon was born in South Korea.* (`011`). |
| **H-03** | Cerrado | §2 (`pasada2`, `pasada4`) y §5 | Cabecera `# Unit X · Page N`, secciones numeradas, citas `>` y `**Pair work.**` sin incrustarse en oraciones ni arrastrar `## 7.` espurio en `010`. |
| **H-04 / D2-02** | Confirmado | §2 (`pasada3`), §3 (`ADR-02`) y §5 | `010` omite el apunte a lápiz *professions or trades* y `011` deja limpias (`☐ \| ☐`) las filas `2..10` (sin los chulos a lápiz en filas `3` y `5`). |
| **H-05** | Cerrado (regla precisada) | §2 (`pasada1_serie_paginas.py`) y §5 | `haven't.pdf` hoja 5 se corrige de `002` a `038` (`serie_corregida`), PDFs cortos sin consenso no infieren falsos números (`dudoso_sin_consenso`), y se mide el % real sobre el lote. |
| **H-06 / D2-01** | Confirmado | §2 (`contratos.py`) y §3 (`ADR-01`) | `ResultadoPasadasHoja` soporta `markdown_directo` y protocolo `RefinadorMarkdownOpcional`. |
| **H-07** | Cerrado | §2 (`servicio.py`) | Se conserva `salida/<Libro>/{pdf,md}/NNN.{pdf,md}` + `indice.csv` auditado y enderezado `90°/270°`. |

---

## 5. Protocolo de Medición Separada (Texto, Estructura y Numeración)

Para distinguir **evidencia medida** de **estimaciones**, la validación de `pdf-smart-a-md-v2` evaluará tres ejes independientes sin mezclar promedios:

1. **Eje 1 · Numeración y Serie (sobre el lote real de `209` hojas / `11` PDFs):**
   - Conteo exacto por `metodo_numero` (`tira_invertida`, `pastilla_aislada`, `serie_inferida`, `serie_corregida`, `preliminar`, `dudoso_sin_consenso`, `sin_lectura`).
   - Prueba obligatoria: hoja 5 de `haven't.pdf` identificada como página **`038`** (`Unit 3 · Page 38`), y prueba unitaria negativa donde un PDF de `20` hojas con solo `2` lecturas (`2/2 = 100%` leído pero `2/20 = 10%` total) **rechaza** inferir la serie.
2. **Eje 2 · Estructura Pedagógica Utilizable (contra los patrones curados contra PDF):**
   - **[002-1.md](file:///c:/Dev/GitHub/pocs-lab/documentos/pdf-smart-a-md/salida/a2/md-v2/002-1.md) (`Page 38`):** `9` filas de opinión × `3` columnas (`Ellen`, `Amber`, `Molly`) = **`27` casillas `☐`**, más bloque de preguntas `1–3` frente a `4–6` con `1` y `2` resueltas y `3–6` vacías.
   - **[010-1.md](file:///c:/Dev/GitHub/pocs-lab/documentos/pdf-smart-a-md/salida/a2/md-v2/010-1.md) (`Page 10`):** banco de `11` ítems de vocabulario + tabla de `2` columnas con únicamente la fila de ejemplo impreso (`skills` | `family gatherings`) y filas restantes vacías (sin lápiz).
   - **[011-1.md](file:///c:/Dev/GitHub/pocs-lab/documentos/pdf-smart-a-md/salida/a2/md-v2/011-1.md) (`Page 11`):** ficha de `4` personas (`Nami`, `Patricia`, `Rolando`, `Mihoko` con solo la fila `1` completada) + tabla `True/False` de `10` filas donde **únicamente la fila `1`** conserva `☒` y `Joon was born in South Korea.` y las filas `2–10` tienen `18` casillas `☐` limpias.
   - **Páginas multicolumna (`159`, `161`):** lectura secuencial columna por columna sin entrelazar renglones horizontales.
3. **Eje 3 · Fidelidad de Texto Impreso (`WER` / `CER` sobre páginas verificadas):**
   - Medida contra el texto impreso real de los patrones curados (`038`, `010`, `011`), verificando desaparición de tokens corruptos (`C onnplete`, `ortgtn`, `Rclanbo`, `Vihoko`, `ccyn;one`).
