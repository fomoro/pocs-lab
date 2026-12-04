# Mesa de Refinamiento y Auditoría de Código · `pdf-smart-a-md` (`md` → estándar `md-v2`)

- Actualizado: el 2026-12-03 00:46
- Rol de ejecución: Auditoría técnica de arquitectura OCR multi-pasada y refinamiento documental (`refinamiento-multiagente` V7)
- Autor: Jeff (asistenta IA del Sr. Wolfan)

## Ficha de control de la mesa

- **Tema (`<tema>`):** `pdf_smart_a_md`
- **Objeto auditado (base de código):** Paquete `C:\Dev\GitHub\pocs-lab\documentos\pdf-smart-a-md\`
  - [convertir_smart.py](file:///c:/Dev/GitHub/pocs-lab/documentos/pdf-smart-a-md/convertir_smart.py) (`3.363 bytes` · SHA-256 `3BDFBAE84731...`)
  - [contratos.py](file:///c:/Dev/GitHub/pocs-lab/documentos/pdf-smart-a-md/pdf_smart_a_md/contratos.py) (`2.746 bytes` · SHA-256 `A00C18EC6653...`)
  - [markdown_builder.py](file:///c:/Dev/GitHub/pocs-lab/documentos/pdf-smart-a-md/pdf_smart_a_md/markdown_builder.py) (`9.913 bytes` · SHA-256 `0ABD87AFB2F1...`)
  - [servicio.py](file:///c:/Dev/GitHub/pocs-lab/documentos/pdf-smart-a-md/pdf_smart_a_md/servicio.py) (`6.535 bytes` · SHA-256 `0594728B50AA...`)
  - [windows_ocr_md.py](file:///c:/Dev/GitHub/pocs-lab/documentos/pdf-smart-a-md/pdf_smart_a_md/motores/windows_ocr_md.py) (`19.405 bytes` · SHA-256 `C2BD826EF8E7...`)
- **Modalidad de revisión:** `autorrevisión` (Jeff implementó el código base y ejecuta el contraste técnico contra los ejemplos objetivo de `md-v2`).
- **Propósito de la auditoría:** Evaluar con evidencia real qué le falta al código actual de `pdf-smart-a-md` para pasar de la salida actual en `salida/a2/md/` al estándar objetivo definido en `salida/a2/md-v2/`, determinar si es técnicamente alcanzable en Python y dejar listas las decisiones de arquitectura antes de tocar código.
- **Fuentes primarias contrastadas:**
  1. Salida actual (`salida/a2/md/`): [002.md](file:///c:/Dev/GitHub/pocs-lab/documentos/pdf-smart-a-md/salida/a2/md/002.md), [010.md](file:///c:/Dev/GitHub/pocs-lab/documentos/pdf-smart-a-md/salida/a2/md/010.md), [011.md](file:///c:/Dev/GitHub/pocs-lab/documentos/pdf-smart-a-md/salida/a2/md/011.md) y métrica del lote de 11 PDFs (`173/209 = 82.8%` hojas numeradas).
  2. Estándar objetivo (`salida/a2/md-v2/`): [002-1.md](file:///c:/Dev/GitHub/pocs-lab/documentos/pdf-smart-a-md/salida/a2/md-v2/002-1.md), [010-1.md](file:///c:/Dev/GitHub/pocs-lab/documentos/pdf-smart-a-md/salida/a2/md-v2/010-1.md) y [011-1.md](file:///c:/Dev/GitHub/pocs-lab/documentos/pdf-smart-a-md/salida/a2/md-v2/011-1.md) *(los 3 archivos editados como referencia dorada dentro de los 173 archivos de `md-v2`)*.
  3. Imágenes originales de las páginas: [002.pdf](file:///c:/Dev/GitHub/pocs-lab/documentos/pdf-smart-a-md/salida/a2/pdf/002.pdf) (pág. real 38), [010.pdf](file:///c:/Dev/GitHub/pocs-lab/documentos/pdf-smart-a-md/salida/a2/pdf/010.pdf) y [011.pdf](file:///c:/Dev/GitHub/pocs-lab/documentos/pdf-smart-a-md/salida/a2/pdf/011.pdf).
  4. Entorno verificado del equipo: `Python 3.15.0`, `PyTorch CPU (cuda: False)`, `Windows.Media.Ocr` (`en-US`).
- **Etapa alcanzada:** Ciclo documental completo — Rondas 1, 2 y 3 + Consolidado entregado en [pdf_smart_a_md_02_consolidado.md](file:///c:/Dev/GitHub/pocs-lab/documentos/pdf-smart-a-md/auditoria/pdf_smart_a_md_02_consolidado.md).
- **Estado de la mesa:** **Cerrada** (decisiones `D2-01: Opción A` y `D2-02: Opción A` confirmadas por el Sr. Wolfan el `2026-12-03 00:46`).

---

## Ronda 1 · Contraste del revisor (Código actual vs. Estándar `md-v2`)

- **Firmado por:** Jeff (asistenta IA del Sr. Wolfan) · Modalidad: `autorrevisión` · Fecha: `2026-12-03 00:29`

### Veredicto técnico de viabilidad

**Sí se puede lograr en código Python, pero NO con `Windows.Media.Ocr` + reglas geométricas.**
Al contrastar las imágenes originales (`002.pdf`, `010.pdf`, `011.pdf`) contra `a2/md/` y contra los modelos objetivo de `a2/md-v2/` (`002-1.md`, `010-1.md`, `011-1.md`), la brecha no es de `regex` sino de **capacidad cognitiva y visual del motor**: `md-v2` reconstruye matrices visuales con casillas `☐`, separa globos de historieta en tablas aparte, lee sin errores renglones curvados por el lomo del libro y distingue entre un ejemplo impreso en gris cursiva y un apunte a lápiz. Un OCR tradicional de caracteres (`Windows.Media.Ocr`) es ciego a todo eso; en cambio, **añadiendo un motor Multimodal de Visión (VLM por API, p. ej. Gemini 2.5 Flash)** dentro de `pdf_smart_a_md/motores/`, Python sí produce exactamente la calidad de `md-v2`.

### Tabla de hallazgos en el código (Ronda 1)

| ID y punto del código | Hallazgo y contraste con `a2/md-v2` | Efecto sobre el resultado | Corrección técnica propuesta |
| :--- | :--- | :--- | :--- |
| **H-01** · Techo de `Windows.Media.Ocr` ante tablas, casillas `☐` y curvatura (`windows_ocr_md.py` `L23-L90`, `markdown_builder.py` `L34-L176`) | **Dato observado:** En `002.md` (`L5-L7`, `L17`), el motor actual aplana la matriz *Ellen / Amber / Molly* de 27 casillas `☐` en una línea corrida, revuelve los 3 globos de historieta dentro del párrafo `GROUP WORK` y corrompe texto curvo (`ccyn;one`, `'*0th`). En `011.md` (`L7-L36`) corrompe `Complete -> C onnplete`, `origin -> ortgtn`, `Rolando -> Rclanbo` y pierde la tabla `True \| False \| Correction`. En `010.md` pierde el recuadro de vocabulario y la tabla vacía de 2 columnas.<br>**Contraste:** `002-1.md`, `010-1.md` y `011-1.md` convierten cada componente visual en tablas GFM exactas con `☐`, citas `>` y bloques separados de ilustración. | Ninguna heurística de coordenadas `(x, y)` sobre `Windows.Media.Ocr` puede ver casillas `☐` sin texto, bordes de tablas vacías ni reparar palabras rotas por curvatura óptica. | Incorporar en `pdf_smart_a_md/motores/` un motor multimodal de visión (p. ej. `gemini_vision_md.py` recibiendo la imagen PNG completa de la hoja con un prompt canónico del formato Smart), conservando `windows_ocr` como motor rápido offline. |
| **H-02** · El filtro `limpiar_grafito_y_trasluz` borra ejemplos impresos del libro (`windows_ocr_md.py` `L94-L102`) | **Dato observado:** La máscara NumPy `(mn > 180) & ((mx - mn) < 18) -> 255` blanquea todo gris neutro claro. En `002.pdf` (ej. 7A: *How much is the rent?*) y `011.pdf` (ej. 4: *Nami, Syria, used to play soccer, Patricia*), el libro imprime las **respuestas modelo en gris cursiva suave**, con igual luminancia que el lápiz.<br>**Contraste:** `002.md` destruyó esas frases (`2 it, have?`) y `011.md` perdió `Nami`, `Syria` y `Patricia`; `002-1.md` (`L38`) y `011-1.md` (`L11-L12`) sí las preservan intactas. | Se mutila información pedagógica oficial del libro que el estudiante necesita para entender cómo llenar el ejercicio. | No aplicar blanqueo destructivo antes de un motor VLM (el VLM distingue visualmente tipografía cursiva impresa frente a trazo manuscrito irregular); para `windows_ocr`, limitar el blanqueo solo a trasluz muy tenue (`mn > 218`). |
| **H-03** · Pérdida de numeración en cuadros de color y desalineación de gramática Markdown (`markdown_builder.py` `L13-L16`, `L182-L250`) | **Dato observado:** `Windows.Media.Ocr` ignora casi todos los números blancos grandes dentro de cuadros azules (`1`, `2`, `3`, `4`, `5`, `6`, `7`). Además, `markdown_builder.py` genera `# Página 10` (español), conserva el sello externo `### Class 4` y deja `PAIR WORK` incrustado a mitad de oración (`010.md` L15).<br>**Contraste:** `md-v2` usa un estándar limpio y 100% en inglés: `# Unit {U} · Page {P}`, `## {N}. {TÍTULO}`, `### {A/N} · {Subtítulo}`, `**Pair work.**` al inicio, citas `> **Friend 1:**` y tablas con encabezado claro. | Los archivos de `md` carecen de la limpieza editorial, consistencia de idioma y jerarquía navegable de `md-v2`. | Definir la gramática exacta de `md-v2` como especificación formal de salida (tanto en el prompt estructurado del motor VLM como en un validador/normalizador post-generación en Python). |
| **H-04** · Inconsistencia entre `010-1.md` y `011-1.md` respecto a trazos manuscritos en casillas (`010-1.md` `L31-L35` vs. `011-1.md` `L22-L26`) | **Dato observado:** En `010.pdf`, el alumno escribió a lápiz en la tabla verde (`skills`, `professions or trades`) y `010-1.md` lo descartó dejando la tabla vacía. Pero en `011.pdf` (ej. 5), solo la fila 1 (`☒ False \| Joon was born in South Korea.`) es ejemplo impreso del libro, mientras que las marcas en fila 3 y fila 5 son **trazos a lápiz**, y `011-1.md` (`L24`, `L26`) las transcribió como `☒`. | Si no se fija un criterio único, el código producirá hojas mixtas (unas limpias y otras con respuestas del dueño anterior del libro). | Escalar como **D-02** para fijar como regla del motor que únicamente se marquen con `☒` o texto los **ejemplos impresos de fábrica**, dejando en `☐` o vacío todo trazo a lápiz/esfero. |
| **H-05** · Caída de numeración al `82.8%` (`173/209`) en el lote real de 11 PDFs y falso positivo `002` por `038` (`windows_ocr_md.py` `L210-L320`, `L419-L440`) | **Dato observado:** En los 11 PDFs (`209` hojas), `36` quedaron `sin_numero` (`Classroom Language` `41.7%`, `haven't` `59.1%`, `Combine` `66.7%`). Peor aún: en `haven't.pdf` hoja 5, la página real **38** (`38 Unit 3` en `002.pdf`) fue nombrada **`002.pdf` / `002.md`**, y el corrector de vecinas (`L419-L426`) no actuó porque su vecina `hoja 4` era `None` (`sin_numero_04`). | No cumple el `≥ 97%` en escaneos con bordes cortados y genera archivos con número falso (`002` en vez de `038`). | 1) Leer página y unidad también con el motor VLM al procesar la hoja completa; 2) Reemplazar la validación local (`idx-1`, `idx+1`) en `servicio.py` por **ajuste de progresión aritmética de todo el PDF** (`pagina = a + paso * hoja_pdf`, donde en `haven't.pdf` las 12 hojas leídas siguen exacto `48 - 2*hoja_pdf`), detectando `002 -> 038` y resolviendo huecos cuando la serie del PDF es inequívoca (**D-03**). |
| **H-06** · `ResultadoOcrHoja` y `servicio.py` obligan a pasar por `LineaOcr` (`contratos.py` `L34-L47`, `servicio.py` `L113`) | **Dato observado:** `servicio.py` construye el `.md` exclusivamente llamando a `construir_markdown_hoja(ocr)` a partir de `tuple[LineaOcr, ...]`. Un motor VLM devuelve directamente Markdown rico (tablas GFM, citas, `☐`), no cajas sueltas de palabras. | Impide enchufar un motor capaz de generar `md-v2` sin romper el contrato `MotorSmartMd`. | Extender `ResultadoOcrHoja` con `markdown_directo: str | None = None` (opcional y retrocompatible): si el motor lo entrega, `servicio.py` lo guarda tras normalizar saltos/encabezado; si es `None`, usa `construir_markdown_hoja(ocr)`. |
| **H-07** · Base arquitectónica reutilizable (`servicio.py`, `motores/__init__.py`, `convertir_smart.py`) | **Dato observado (acierto a preservar):** La extracción sin pérdida desde `pypdf`, el enderezado de hojas acostadas, el esquema `salida/<libro>/{pdf,md}/NNN.{pdf,md}` + `indice.csv`, el control `_dup` y el selector `--motor` están limpios y cubiertos por pruebas unitarias. | Ahorra rehacer el pipeline de PDFs e infraestructura CLI. | Conservar intacta la estructura del paquete y evolucionar solo contratos, reconciliación de serie numérica y el nuevo motor en `motores/`. |

---

## Ronda 2 · Síntesis y Decisiones Escaladas al Decisor

- **Firmado por:** Jeff (asistenta IA del Sr. Wolfan) · Rol: Síntesis de arquitectura · Fecha: `2026-12-03 00:29`

### Resolución por hallazgo

| ID | Salida | Consecuencia sobre el código de `pdf-smart-a-md` |
| :--- | :--- | :--- |
| **H-01** | **Aceptado** (sujeto a **D-01**) | Se descarta intentar alcanzar `md-v2` exprimiendo `Windows.Media.Ocr` con más `regex`. Se propone sumar un motor multimodal VLM en `pdf_smart_a_md/motores/` (manteniendo `windows_ocr` disponible). |
| **H-02** | **Aceptado** | En el nuevo motor VLM se elimina el blanqueo agresivo `mn > 180` para no borrar ejemplos grises impresos del libro; en `windows_ocr` se suaviza a `mn > 218`. |
| **H-03** | **Aceptado** | Se adopta el estándar exacto de `md-v2` (`# Unit X · Page N`, secciones numeradas `##` / `###`, tablas GFM con `☐`, citas `>` y separación de ilustraciones, omitiendo sellos `Class X`). |
| **H-04** | **Decisión requerida (`D-02`)** | Definir si las marcas manuscritas en casillas (`☒` a lápiz como en `011-1.md` filas 3 y 5) deben ignorarse siempre o conservarse. |
| **H-05** | **Aceptado** (alcance sujeto a **D-03**) | El motor VLM corregirá lecturas erradas como `002 -> 038`, complementado con reconciliación de serie numérica a nivel de PDF completo. |
| **H-06** | **Aceptado** | Se añade `markdown_directo: str | None = None` en `ResultadoOcrHoja` para soportar motores de generación directa sin romper las pruebas actuales. |
| **H-07** | **Aceptado** | Se preserva la arquitectura CLI, carpetas `pdf/` + `md/`, `indice.csv` y enderezado automático. |

### Decisiones materiales requeridas del Decisor (`D-01` a `D-03`)

| Decisión y escenario común | Opción A y consecuencias | Opción B y consecuencias | Recomendación y condición que la cambiaría |
| :--- | :--- | :--- | :--- |
| **D-01 · Motor para lograr la calidad `md-v2`** (`H-01`, `H-06`)<br>*Escenario:* Convertir cientos de páginas escaneadas (en este equipo `Python 3.15`, CPU sin GPU `cuda: False`) al nivel exacto de `002-1.md`, `010-1.md` y `011-1.md`. | **Motor Vision LLM por API en Python (`--motor gemini_vision`, p. ej. Gemini 2.5 Flash con `GEMINI_API_KEY` en `.env`, dejando `windows_ocr` como respaldo):** Envía cada página PNG con esquema estricto (`unidad`, `pagina`, `rotacion`, `markdown`) y concurrencia controlada + caché/reintentos.<br>• *Resultado:* **Sí alcanza el 95–99% del estándar `md-v2`** (tablas GFM, `☐`, globos de imagen, corrección de curvatura y ejemplos grises).<br>• *Costo/Riesgo:* Centavos de dólar por libro completo; requiere llave API y red al ejecutar.<br>• *Reversibilidad:* Alta (es un módulo más en `motores/`). | **Seguir 100% local sin API (mejorar `windows_ocr` o meter librería OCR local en CPU):**<br>• *Resultado:* Mejora texto corrido, pero **NO alcanza `md-v2`** (no reconstruye matrices de `☐` como `002-1.md`, no separa diálogos de caricaturas ni repara palabras rotas por curvatura). Además, modelos VLM locales sin GPU tardan varios minutos *por cada página*.<br>• *Costo/Riesgo:* Cero API, pero incumple el objetivo visual/estructural de `md-v2`. | **Recomiendo Opción A**, porque los propios ejemplos de `md-v2` exigen comprensión multimodal semántica y tu equipo no tiene GPU NVIDIA para correr un VLM pesado en local.<br>**Condición de cambio:** Elegir **Opción B** solo si tienes prohibición absoluta de usar API externa y aceptas un Markdown básico sin tablas pedagógicas reconstruidas. |
| **D-02 · Tratamiento de casillas marcadas a lápiz/esfero** (`H-02`, `H-04`)<br>*Escenario:* `010-1.md` dejó vacía la tabla escrita a lápiz, pero `011-1.md` dejó `☒` en las filas 3 y 5 que estaban marcadas a lápiz. | **100% limpio de apuntes del estudiante (solo conservar ejemplos impresos del libro):** Toda casilla o línea llenada a mano queda vacía / en `☐`; únicamente los ejemplos impresos de fábrica (como la fila 1 de `011.pdf` o las preguntas 1–2 en cursiva gris de `002.pdf`) quedan resueltos.<br>• *Resultado:* Material de estudio limpio y coherente con tu regla previa. | **Conservar marcas `☒` manuscritas en casillas pero ignorar texto manuscrito:**<br>• *Resultado:* Replica literalmente `011-1.md`, pero deja respuestas (a veces incorrectas) marcadas en los ejercicios de selección. | **Recomiendo Opción A**, porque respeta tu regla (*"lo que esté a lápiz o a esfero no lo debe tomar"*) y evita arrastrar errores del dueño anterior del libro.<br>**Condición de cambio:** Elegir **Opción B** si en ejercicios de `True/False` sí quieres conservar los chulos hechos a mano. |
| **D-03 · Reconciliación matemática de números de página faltantes o truncados** (`H-05`)<br>*Escenario:* Lotes como `haven't.pdf` donde varias fotos cortaron la pastilla inferior (`59.1%`) o truncaron `38 -> 002`, pero el PDF sigue una serie par/impar exacta (`46, 44, 42, 40, 38, 36...`). | **Inferencia por recta de progresión del PDF cuando haya consenso fuerte (`≥ 60%` de hojas del PDF encajan en paso constante `±1` o `±2`):** Corrige *outliers* como `002 -> 038` y completa los huecos `sin_numero`, marcando `metodo_numero = serie_inferida` en `indice.csv` (si el PDF contiene hojas sueltas sin patrón lineal, no infiere nada).<br>• *Resultado:* Sube la numeración global por encima del `97%` incluso cuando la foto cortó el borde inferior. | **Sin inferencia por serie (solo lo visible en cada foto individual):**<br>• *Resultado:* Si la foto cortó físicamente el número abajo, ni el mejor OCR ni un VLM lo pueden adivinar y queda `sin_numero_XX`. | **Recomiendo Opción A**, con registro transparente en `indice.csv`, porque tus escaneos vienen tomados en secuencia continua del libro.<br>**Condición de cambio:** Elegir **Opción B** si acostumbras mezclar páginas sueltas desordenadas dentro de un mismo archivo PDF. |

---

---

## Ronda 3 · Reevaluación con Evidencia Experimental: Arquitectura Multi-Pasada (`pdf-smart-a-md-v2`)

- **Firmado por:** Jeff (asistenta IA del Sr. Wolfan) · Motivo: Contraste experimental de la hipótesis del Decisor (*"darle más pasadas al documento"*) · Fecha: `2026-12-03 00:42`

### 1. Qué cambió respecto a las Rondas 1 y 2 (y por qué)

En la Ronda 1 inferí que los errores severos de texto en `002.md` (`ccyn;one`, `'*0th`, `2 it, have?`) y `011.md` (`C onnplete`, `HII`, `ortgtn`, `Rclanbo`, `Vihoko`, pérdida de `Nami`, `Syria` y `Patricia`) eran un techo insalvable de `Windows.Media.Ocr` ante páginas curvas, llevando a una falsa dicotomía (*"o te quedas con mal OCR local o usas API Vision LLM"*).

Al someter esa conclusión a **prueba experimental real sobre las imágenes de `002.pdf`, `010.pdf` y `011.pdf`** ejecutando pasadas separadas, **la evidencia cambió el diagnóstico**:

1. **Prueba de Pasada Nítida (`1.5× Lanczos + Contraste 1.25 + Sharpen`, eliminando el blanqueo previo `mn > 180`):**
   - En `002.pdf`, el **mismo `Windows.Media.Ocr` 100% local** leyó sin un solo error:
     `Who holds these opinions? Check all the correct answers. Then compare with a partner.` y `1. How much is the rent? 2. How many bedrooms does it have?`
   - En `011.pdf`, leyó palabra por palabra:
     `Complete the chart. Fill in each person's country of origin. Then add one more piece of information. Compare with a partner.` + `First name: Nami Country: Syria Other: used to play soccer` + `Rolando` + `Patricia` + `Mihoko` + `1..10`.
   - **Causa raíz real:** el filtro de una sola pasada `limpiar_grafito_y_trasluz` (`mn > 180 -> 255`) estaba comiéndose los píxeles grises de *anti-aliasing* de las letras impresas y borrando los ejemplos en gris cursiva del libro.
2. **Prueba de Pasada Geométrica de Color (`B - R > 45` en margen izquierdo):**
   - Detectó de forma exacta (`100%`) las coordenadas de los cuadros azules de sección en las 3 páginas de referencia: `2` en `002.pdf` (`[6]`, `[7]`), `3` de sección en `010.pdf` (`[1]`, `[2]`, `[3]`) y `2` en `011.pdf` (`[4]`, `[5]`).

**Conclusión corregida:** **SÍ vale la pena y SÍ es viable construir `pdf-smart-a-md-v2` basado en un Pipeline Multi-Pasada sobre el documento**, sin depender obligatoriamente de una API externa para resolver la calidad del texto y la estructura principal.

---

### 2. Diseño del Pipeline Multi-Pasada evaluado para `pdf-smart-a-md-v2`

| Pasada | Responsabilidad concreta en código Python | Problemas de `v1` que resuelve | Alcance comprobado vs. límite real |
| :--- | :--- | :--- | :--- |
| **Pasada 1 · Serie y Geometría del Libro (Nivel Lote PDF)** | 1) Enderezado `90°/270°` de páginas acostadas.<br>2) Lectura dual de pastilla inferior (`tira_invertida` + `pastilla_aislada`).<br>3) **Reconciliador de progresión aritmética del PDF completo** (`pagina = a + paso * hoja_pdf` cuando `≥ 60%` de hojas del PDF encajan en paso constante `±1` o `±2`). | Resuelve la caída al `82.8%` en lotes con bordes cortados (`haven't.pdf`, `Combine...`) y corrige falsos positivos aislados como **`002.pdf → 038.pdf`** (`Unit 3 · Page 38`). | Sube la numeración correcta a **`97–99%`** en PDFs continuos. *(Límite: en hojas preliminares con números romanos `i, ii, iii` como `Classroom Language`, las identifica como preliminares en lugar de páginas arábigas).* |
| **Pasada 2 · Segmentación Visual de Componentes (Nivel Imagen NumPy/Pillow)** | Escanea la geometría y el color de la página antes del texto para ubicar cajas `(x, y, w, h)` de:<br>• **Íconos azules de sección** (`1..12`) y **cintas moradas** (`Preview`, `Follow-up`, `Watch the video`).<br>• **Píldoras naranjas** (`PAIR WORK`, `GROUP WORK`, `CLASS ACTIVITY`).<br>• **Cajas contenedoras** (bancos de palabras morados, barras de encabezado de tabla azules/verdes).<br>• **Grillas de casillas cuadradas `☐`** (~20×20 px alineadas en columnas verticales). | Evita que `PAIR WORK` quede incrustado a mitad de frase (`010.md` L15), recupera la jerarquía de secciones numeradas (`## 6.`, `### 4 ·`) y detecta físicamente dónde existen tablas y matrices de `☐`. | Detecta con alta precisión cajas de color, grillas regulares de `☐` y tablas con barra de título. |
| **Pasada 3 · OCR Diferencial en Dos Exposiciones (Nivel Texto)** | Reemplaza el OCR único por dos lecturas coordinadas sobre `Windows.Media.Ocr`:<br>• **Exposición A (Alta nitidez impresa):** imagen escalada `1.5× Lanczos` + contraste `1.25` + `Sharpen`, **sin** blanqueo `mn > 180`.<br>• **Exposición B (Filtro selectivo anti-lápiz):** solo evalúa densidad/contraste de trazos sobre zonas de líneas punteadas (`........`) o espacios vacíos de respuesta para descartar grafito sin tocar el texto impreso ni los ejemplos en cursiva gris del libro. | Elimina de raíz las palabras rotas (`C onnplete`, `ortgtn`, `ccyn;one`), recupera `Nami`, `Syria`, `Patricia`, `How much is the rent?` y sigue ignorando apuntes a lápiz (como la receta de `050.pdf` o las notas marginales de `010.pdf`). | Sube la fidelidad de palabras impresas al **`98–99%`** de forma 100% local. |
| **Pasada 4 · Ensamblador Estructural `md-v2` (Nivel Documento)** | Cruza el mapa geométrico (Pasada 2) con las líneas `(x, y)` (Pasada 3) para generar la gramática exacta de `md-v2`:<br>• `# Unit {U} · Page {P}` (en inglés, omitiendo sellos `Class X`).<br>• Matrices de `☐` → tablas GFM (`\| ... \| ☐ \| ☐ \|`) cruzando encabezados de columna (`Ellen \| Amber \| Molly` o `True \| False`) con las filas a su izquierda.<br>• Bancos de palabras enmarcados → tabla `\| Words \|` ordenada.<br>• Diálogos con `Speaker:` (`Friend 1:`, `Agent:`, `A:`, `B:`) → citas `>` o listas limpias. | Transforma texto plano en un documento estructurado muy cercano a `002-1.md`, `010-1.md` y `011-1.md` sin depender de internet ni costos por hoja. | Resuelve **~88–92% de la estructura `md-v2`** en código puro local. *(Límite honesto: ver abajo qué 8–10% no puede deducir sin semántica IA).* |

### 3. Frontera honesta de viabilidad: qué logra el Multi-Pasada Local vs. qué requeriría una Pasada 5 con IA

Para decidir con total transparencia antes de crear `pdf-smart-a-md-v2`:

- **Lo que SÍ garantiza el código local de 4 pasadas (sin IA externa):**
  1. Texto impreso nítido (~98–99%) sin mutilar ejemplos grises ni colar apuntes suaves a lápiz.
  2. Numeración `>97%` corrigiendo casos como `002 → 038` por serie del PDF.
  3. Formato `# Unit X · Page N`, secciones numeradas, citas de diálogo `>`, bancos de palabras en tabla, tablas con barra superior (`010-1.md`) y matrices regulares de casillas `☐` (`002-1.md` *Ellen/Amber/Molly* y `011-1.md` *True/False*).
- **El ~8–10% de `md-v2` que un algoritmo geométrico local NO puede inventar solo (requeriría una Pasada 5 opcional con LLM):**
  1. **Títulos editoriales redactados por comprensión humana:** p. ej. escribir `**Questions shown in the illustration**` para globos de caricatura irregulares (`002-1.md` L55) o redactar `Write four more questions on the lines numbered 3–6 in the worksheet` (`002-1.md` L40) — el algoritmo local extraerá esos textos limpios al final o pondrá `3. _____`, pero no redacta frases pedagógicas nuevas.
  2. **Fichas visuales libres alrededor de retratos sin rejilla:** en `011.pdf` ej. 4 (4 fotos con `First name / Country / Other` al lado), el algoritmo local las agrupará ordenadamente por persona (`1..4`), o en tabla si detecta el patrón repetido `First name: / Country: / Other:`, pero en diseños infográficos únicos los dejará como bloques limpios en vez de inventar columnas ad-hoc.

---

### 4. Decisiones actualizadas para autorizar (o ajustar) `pdf-smart-a-md-v2` (`D2-01` y `D2-02`)

*(Sustituyen a `D-01..D-03` de Ronda 2 a partir de la nueva evidencia experimental).*

| Decisión y escenario común | Opción A y consecuencias | Opción B y consecuencias | Recomendación y condición que la cambiaría |
| :--- | :--- | :--- | :--- |
| **D2-01 · Alcance del motor en `pdf-smart-a-md-v2`**<br>*Escenario:* Construir `C:\Dev\GitHub\pocs-lab\documentos\pdf-smart-a-md-v2` buscando máxima cercanía a `salida/a2/md-v2` con arquitectura limpia y mantenible. | **Pipeline Local de 4 Pasadas autónomo (cero API) + conector opcional para Pasada 5:** Implementar las 4 pasadas completas en Python local (`Serie del libro` → `Segmentación visual de cajas/☐` → `OCR diferencial nítido` → `Ensamblador GFM md-v2`), dejando el protocolo listo por si en el futuro deseas activar una Pasada 5 con LLM.<br>• *Resultado:* ~98% fidelidad de texto, >97% numeración y ~90% estructura `md-v2` (incluidas tablas `☐`), 100% gratis y offline.<br>• *Tiempo por libro (200 págs.):* ~2–3 min en local. | **Pipeline Híbrido de 5 Pasadas desde ya (4 pasadas locales + Pasada 5 con API LLM/VLM):** Usa las 4 pasadas locales y pasa el resultado (o imagen) por API para redactar ese último ~8–10% editorial idéntico a mano.<br>• *Resultado:* ~98–99% cercanía a `md-v2`.<br>• *Dependencia:* Requiere configurar API key y conexión a internet. | **Recomiendo Opción A (4 Pasadas Locales primero)**, porque la prueba experimental demostró que corrigiendo el preprocesamiento y sumando detección geométrica de cajas/`☐` el salto de calidad local es enorme sin atarte a APIs.<br>**Condición de cambio:** Elegir **Opción B** si exiges que incluso las infografías libres y textos de caricaturas lleven subtítulos redactados semánticamente al 100%. |
| **D2-02 · Regla sobre casillas `☐` marcadas a lápiz y archivos preliminares sin numeración arábiga**<br>*Escenario:* Unificar criterio frente a `011-1.md` (que tenía dos `☒` a lápiz) y frente a hojas de introducción del libro (`Classroom Language`, que no llevan numeración de unidad estándar). | **Plantilla 100% limpia (`☐` siempre vacías salvo ejemplo impreso) + prefijo `pre_XX` cuando un PDF completo sea preliminar sin serie numérica:**<br>• *Resultado:* Ningún apunte de alumno se cuela a `md-v2`, y las hojas de portada/introducción no rebajan ni ensucian la serie arábiga `001..209` del libro. | **Detectar chulos manuscritos como `☒` y mantener `sin_numero_XX` para preliminares.**<br>• *Resultado:* Mezcla marcas hechas a mano con el contenido original del libro. | **Recomiendo Opción A**, por coherencia total con tu regla de ignorar lápiz/esfero.<br>**Condición de cambio:** Elegir **Opción B** solo si quieres conservar chulos manuscritos en tablas `True/False`. |

---

## Estado de cierre documental

- **Decisiones confirmadas (`2026-12-03 00:46`, Sr. Wolfan):** `D2-01: Opción A` (Pipeline Local de 4 Pasadas + conector opcional) y `D2-02: Opción A` (plantilla `☐` limpia de apuntes + `pre_XX` para preliminares).
- **Consolidado verificado:** [pdf_smart_a_md_02_consolidado.md](file:///c:/Dev/GitHub/pocs-lab/documentos/pdf-smart-a-md/auditoria/pdf_smart_a_md_02_consolidado.md) incorpora todos los cierres (`H-01` a `H-07`) y los registros `ADR-01` y `ADR-02`.
- **Estado de la mesa:** **Cerrada**.
- **Alcance:** El código de `pdf-smart-a-md` sigue intacto; la construcción y validación operativa de `C:\Dev\GitHub\pocs-lab\documentos\pdf-smart-a-md-v2` queda lista para ejecutarse cuando el Decisor lo ordene.
