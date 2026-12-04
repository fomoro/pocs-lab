# Mesa de Refinamiento y Auditoría · Consejo de Juristas (`v2/index.html` → Propuesta `v3`)

- Actualizado: el 2026-11-27 22:33
- Rol de ejecución: Auditoría UX/UI App-First (`0% Scroll`) y diseño de propuesta `v3` (`refinamiento-multiagente` V7)
- Autor: Jeff (asistenta IA del Sr. Wolfan)

## Ficha de control de la mesa

- **Tema (`<tema>`):** `v2_index` *(distinguido de `index_01_refinamiento.md`, que auditó y cerró `v1/index.html`)*
- **Objeto auditado (base):** [v2/index.html](file:///c:/Dev/GitHub/pocs-lab/web/consejo-de-juristas/html/v2/index.html)
- **Identificación de la revisión base:** SHA-256 `1DD4B788D63269B0D83B74FD939E0A20B08C667B8F79199CE03A1FA651B356E9` · `34.596 bytes` · `778 líneas` · `2026-11-27 22:11:21`
- **Modalidad de revisión:** `autorrevisión` (Jeff produjo `v2/index.html` y ejecuta esta auditoría comparativa por instrucción expresa del Decisor).
- **Propósito de la auditoría:** Diagnosticar por qué `v2/index.html`, pese a reducir el texto, **sigue viéndose y comportándose en celular como un sitio web con scroll** en lugar de una **App móvil sin scroll global** y con estética moderna tipo Apple/Ionic; extraer los patrones ganadores del referente [02-poc-look-and-feel/index.html](file:///c:/Dev/GitHub/_por_revisar/FullStack_Net_Angular/Cavipetrol/02-poc-look-and-feel/index.html) y dejar estructurada la **propuesta `v3`** sin implementar código todavía.
- **Fuentes primarias contrastadas:**
  1. Criterio del Decisor: en celular debe verse y sentirse como una **App sin scroll** (no como página web) y elevar su *look & feel* al nivel moderno, limpio y profesional de `02-poc-look-and-feel`.
  2. Referente ejemplar: [02-poc-look-and-feel/index.html](file:///c:/Dev/GitHub/_por_revisar/FullStack_Net_Angular/Cavipetrol/02-poc-look-and-feel/index.html), [PROPUESTAS_MOVIL.md](file:///c:/Dev/GitHub/_por_revisar/FullStack_Net_Angular/Cavipetrol/02-poc-look-and-feel/PROPUESTAS_MOVIL.md), [propuesta1_tabs.png](file:///c:/Dev/GitHub/_por_revisar/FullStack_Net_Angular/Cavipetrol/02-poc-look-and-feel/propuestas_movil/propuesta1_tabs.png) y [propuesta3_bottomsheet.png](file:///c:/Dev/GitHub/_por_revisar/FullStack_Net_Angular/Cavipetrol/02-poc-look-and-feel/propuestas_movil/propuesta3_bottomsheet.png).
  3. [poc/SKILL.md](file:///c:/Dev/GitHub/Agentes/Proto/Skills/html/poc/SKILL.md) (`L15-L23`: `height: 100vh; overflow: hidden`, estética Apple `#f5f5f7` / `#ffffff`, estructura `<ion-tab-bar>`) y [poc other/SKILL.md](file:///c:/Dev/GitHub/Agentes/Proto/Skills/html/poc%20other/SKILL.md) (Bootstrap-first 5.3, estados y accesibilidad).
  4. Modelo de negocio: [regionaldeabogados/index.txt](file:///c:/Dev/GitHub/pocs-lab/extraccion-de-datos/web-scraping/extractor_general/output/regionaldeabogados/index.txt) + [README.md](file:///c:/Dev/GitHub/pocs-lab/web/consejo-de-juristas/README.md) + [posible logo.png](file:///c:/Dev/GitHub/pocs-lab/web/consejo-de-juristas/posible%20logo.png).
- **Etapa alcanzada:** Ciclo completo — Ronda 1 + Ronda 2 + Consolidación entregada en [v3/index.html](file:///c:/Dev/GitHub/pocs-lab/web/consejo-de-juristas/html/v3/index.html) tras orden del Decisor.
- **Estado de la mesa:** **Cerrada** (pendiente únicamente de validación visual del usuario en navegador).

---

## Ronda 1 · Contraste del revisor (`v2` vs. `02-poc-look-and-feel` y `poc/SKILL.md`)

- **Firmado por:** Jeff (asistenta IA del Sr. Wolfan) · Modalidad: `autorrevisión` · Fecha: `2026-11-27 22:20`

### Diagnóstico raíz

En la ronda anterior recomendé erróneamente en `D-01` una **micro-landing con scroll corto** en lugar del **App-Shell sin scroll global**. Como resultado, `v2` recortó palabras pero **conservó el ADN de página web**: apila secciones una debajo de otra (`Hero` + `Áreas` + `Experiencias` + `Footer`), usa un bloque oscuro pesado tipo *banner publicitario* arriba y pone botones flotantes abajo en vez de una barra de pestañas nativa. Cuando lo abres en el celular haces scroll vertical y ves un pie de página web; cuando abres `02-poc-look-and-feel`, ves **superficies blancas luminosas tipo iOS**, **pestañas inferiores `<ion-tab-bar>` que cambian de vista sin hacer scroll** y, en escritorio, un **tablero multi-columna simultáneo**.

### Tabla de hallazgos sobre `v2/index.html` (Ronda 1)

| ID y punto de la base (`v2`) | Hallazgo y contraste con fuente primaria | Efecto sobre el resultado | Corrección propuesta para `v3` |
| :--- | :--- | :--- | :--- |
| **H2-01** · Scroll vertical global en móvil y ausencia de `Bottom Tab Bar` (`v2` `L31-L39`, `L185-L294`, `L309-L321`) | **Dato observado:** `v2` apila 3 secciones + `footer` en una sola columna vertical (`~1.180 px` de alto en móvil) sin `height: 100dvh; overflow: hidden`. Su barra inferior (`L309-L321`) contiene botones de modal, no pestañas de navegación.<br>**Contraste:** Viola `poc/SKILL.md` `L16` (*"Cero Scroll Vertical Global: `height: 100vh` y `overflow: hidden`"*), `L33` (*"Estructura Ionic-Ready: `<ion-tab-bar>`"*) y el patrón probado en [02-poc-look-and-feel/index.html](file:///c:/Dev/GitHub/_por_revisar/FullStack_Net_Angular/Cavipetrol/02-poc-look-and-feel/index.html) (`L229-L290`, `L581-L594`: `.apple-tab-bar` de `64px` que conmuta vistas `.tab-pane-mobile` con animación `fadeInTab`). | En el celular se percibe inmediatamente como una página web móvil tradicional y no como una aplicación nativa. | En móvil (`<768px`), fijar un contenedor `app-shell` de `100dvh` con `overflow: hidden` y barra inferior `.apple-tab-bar` (ícono + etiqueta activa) que conmute vistas independientes sin scroll de página (permitiendo `overflow-y: auto` únicamente dentro de un contenedor interno puntual si una pantalla baja como `375×667` lo requiere). |
| **H2-02** · Bloque Hero oscuro tipo "banner web" frente a estética blanca luminosa Apple (`v2` `L79-L81`, `L188-L234`) | **Dato observado:** `v2` abre con un rectángulo grande en gradiente azul oscuro casi negro (`.cj-hero`) con título `display-6` y dos botones `btn-lg` apilados que consumen más de media pantalla móvil.<br>**Contraste:** `poc/SKILL.md` `L21-L23` y `02-poc-look-and-feel` (`L21-L34`, `L69-L125` y [propuesta1_tabs.png](file:///c:/Dev/GitHub/_por_revisar/FullStack_Net_Angular/Cavipetrol/02-poc-look-and-feel/propuestas_movil/propuesta1_tabs.png)) logran un aspecto moderno y ejecutivo usando **tarjetas blancas puras (`#ffffff`) sobre fondo `#f5f5f7`**, bordes finos `rgba(0,0,0,0.06)`, sombras suaves `0 4px 20px rgba(0,0,0,0.04)`, radios de `16px` y *tracking* tipográfico ajustado (`-0.02em`). | El bloque oscuro masivo avejenta el diseño y lo acerca a una *landing* jurídica clásica en vez de una interfaz limpia, fresca y confiable estilo iOS. | Reemplazar el banner oscuro pesado por **tarjetas blancas Apple (`#ffffff`) sobre `#f5f5f7`**, usando el **azul profundo (`#14283d`)** y el **dorado discreto (`#c5a059`)** como acentos de alta precisión (emblema, titulares limpios, pestaña activa, botón primario y *badges* translúcidos suaves). |
| **H2-03** · Pantalla inicial pasiva ("folleto") y `<footer>` web visible en celular (`v2` `L188-L234`, `L297-L306`) | **Dato observado:** En `v2`, la vista inicial solo ofrece botones para abrir popups y termina en un `<footer>` web (`L297-L306`).<br>**Contraste:** En `02-poc-look-and-feel` (`L376-L486` y `L597`), la primera pestaña entrega **interacción útil directa dentro de una `card-apple`** (con *overlay* translúcido de carga `L210-L220` y respuesta en sitio), y el `<footer>` está oculto en móvil (`d-none d-md-block`). | Una app móvil no tiene pie de página web; además, obligar a abrir un modal desde el primer toque resta sensación de herramienta viva e inmediata. | Ocultar el `<footer>` en móvil (`d-none d-md-block`) e integrar la acción de ayuda en una `card-apple` limpia y directa en la Pestaña 1 (reservando los *Bottom Sheets* estilo iOS de [propuesta3_bottomsheet.png](file:///c:/Dev/GitHub/_por_revisar/FullStack_Net_Angular/Cavipetrol/02-poc-look-and-feel/propuestas_movil/propuesta3_bottomsheet.png) para el detalle de áreas o reglas). |
| **H2-04** · Escritorio apilado como web vertical en lugar de vista simultánea tipo dashboard/app (`v2` `L185-L294`) | **Dato observado:** En pantallas `≥768px`, `v2` simplemente ensancha las mismas 3 filas apiladas verticalmente.<br>**Contraste:** `poc/SKILL.md` `L12` y `02-poc-look-and-feel` (`L283-L290`, `L373-L575`) ocultan el `.apple-tab-bar` en escritorio y muestran **todos los paneles simultáneamente en columnas paralelas (`row` / `col-lg-5` + `col-lg-7`)** aprovechando el ancho sin duplicar código. | En computador sigue viéndose como una página larga en vez de una aplicación web ejecutiva donde acción, especialidades y respaldo se ven de un solo vistazo. | Usar el mismo HTML con clases `.tab-pane-mobile`: en móvil se conmuta 1 pestaña a la vez sin scroll; en escritorio (`≥992px`) se despliegan en paralelo (columna izquierda: *Solicitud inmediata*; columna derecha: *Áreas 3×2 + Indicadores y experiencias*). |
| **H2-05** · Falta de micro-acabados visuales de `02-poc-look-and-feel` (`v2` `L18-L171`) | **Dato observado:** `v2` no incorporó el suavizado tipográfico `-webkit-font-smoothing: antialiased`, el *letter-spacing* negativo en titulares/cifras (`-0.02em` / `-0.03em`), las curvas de animación `cubic-bezier(0.16, 1, 0.3, 1)`, los inputs `.input-apple` (`#fafafa` → `#ffffff` al enfocar), las tarjetas de indicadores `.metric-card` ni el *overlay* translúcido de carga (`backdrop-filter: blur(4px)`). | Aunque `v2` es ordenado, carece de esa textura pulida y moderna de producto real que destaca en `02-poc-look-and-feel`. | Incorporar esos tokens de acabado Apple adaptados a la paleta de Consejo de Juristas, manteniendo **Bootstrap 5.3 + Bootstrap Icons + Vanilla JS** (sin traer las dependencias antiguas de `02-poc-look-and-feel`: Bootstrap 4.6, jQuery ni AdminLTE). |
| **H2-06** · Elementos de `v2` que sí funcionan y deben conservarse (`v2` `L175-L180`, `L454-L535`) | **Dato observado (aciertos a preservar):** 1) Emblema SVG de la balanza fiel a [posible logo.png](file:///c:/Dev/GitHub/pocs-lab/web/consejo-de-juristas/posible%20logo.png); 2) Vocabulario cotidiano y corto en las 6 áreas (*Familia, Laboral, Civil y Arriendos, Empresas, Ante el Estado, Herencias y Daños*); 3) Separación clara del modelo de negocio de `regionaldeabogados` (orientación inicial gratuita de 4 datos vs. cotización privada de representación); 4) `0` estilos en línea. | Mantienen la promesa de negocio sin carreta y la limpieza técnica alcanzada tras `v1`. | Conservar en `v3` este copy ultra-conciso, el emblema SVG y la lógica separada de orientación vs. cotización dentro de la nueva arquitectura App-First. |

---

## Ronda 2 · Síntesis y Propuesta Estructurada para `v3`

- **Firmado por:** Jeff (asistenta IA del Sr. Wolfan) · Rol: Síntesis y diseño de propuesta `v3` · Fecha: `2026-11-27 22:20`

### Resolución por hallazgo

| ID | Salida | Aplicación en la propuesta `v3` |
| :--- | :--- | :--- |
| **H2-01** | **Aceptado** | Móvil con `height: 100dvh; overflow: hidden` y barra inferior `.apple-tab-bar` (`64px` + *safe-area*) estilo Ionic que conmuta vistas sin scroll global (detalle exacto de pestañas en **D2-02**). |
| **H2-02** | **Aceptado** | Cambio total de piel visual: lienzo `#f5f5f7`, tarjetas blancas `#ffffff` con sombra imperceptible y bordes finos, usando azul profundo `#14283d` y dorado `#c5a059` como acentos ejecutivos limpios (sin bloque oscuro gigante). |
| **H2-03** | **Aceptado** | `<footer>` oculto en móvil (`d-none d-lg-block`); la Pestaña 1 presenta una experiencia interactiva directa en tarjeta blanca Apple (modalidad exacta en **D2-01**). |
| **H2-04** | **Aceptado** | Diseño único *Responsive App-to-Workbench*: en móvil pestañas conmutadas sin scroll; en escritorio vista simultánea a 2 columnas sin barra inferior. |
| **H2-05** | **Aceptado** | Adopción de `.card-apple`, `.metric-card`, `.input-apple`, `.overlay-apple` con *blur* y transiciones `cubic-bezier(0.16, 1, 0.3, 1)` sobre Bootstrap 5.3 puro (sin jQuery ni AdminLTE). |
| **H2-06** | **Aceptado** | Se conservan el copy breve de `v2` (`<200` palabras por vista), el emblema SVG y la separación entre orientación gratuita y cotización privada. |

---

### Arquitectura propuesta para `v3` (inspirada en `02-poc-look-and-feel`)

```mermaid
flowchart TD
  subgraph Movil["Vista Celular (< 992px) · 100dvh · 0% Scroll Global"]
    Top["Navbar Apple Translúcida (48px): Logo SVG + Consejo de Juristas + Badge '100% Virtual'"]
    Body["Contenedor Activo (flex-grow-1, sin scroll de página)"]
    TabBar["Bottom Tab Bar Estilo Ionic (64px): 1. Ayuda · 2. Especialidades · 3. Respaldo"]

    Top --> Body --> TabBar

    Body --> T1["Pestaña 1 · Ayuda Inmediata\nHero blanco de 1 línea + Selector segmentado iOS\n(Orientación Gratis | Cotizar Caso)\nFormulario corto .input-apple + Overlay de envío"]
    Body --> T2["Pestaña 2 · Especialidades\nGrilla limpia 2x3 de tarjetas blancas Apple\nAl tocar un área -> Bottom Sheet iOS con 3 ejemplos\ny pase directo a Pestaña 1 con el tema cargado"]
    Body --> T3["Pestaña 3 · Respaldo y Reglas\n4 Metric Cards Apple (1ª Gratis · Virtual · SIRNA · S.A.S.)\nCarrusel horizontal de 3 casos cortos\nBotón/Píldora para ver las 4 reglas de gratuidad"]
  end

  subgraph Desktop["Vista Escritorio (>= 992px) · Simultánea Multi-Panel"]
    DTop["Navbar Superior Limpia + Acceso rápido a Reglas"]
    DGrid["Grilla Bootstrap 2 Columnas (Todo visible a la vez, sin Bottom Tab Bar)"]
    DCol1["Columna Izquierda (col-lg-5): Tarjeta fija de Ayuda / Cotización"]
    DCol2["Columna Derecha (col-lg-7): Métricas Apple + Grilla 3x2 de Áreas + Experiencias"]
    DFoot["Footer Minimalista (Solo Escritorio · Aviso discreto POC)"]

    DTop --> DGrid
    DGrid --> DCol1
    DGrid --> DCol2
    DGrid --> DFoot
  end
```

### Qué tomamos y qué depuramos de `02-poc-look-and-feel`

| Aspecto | Qué tomamos de `02-poc-look-and-feel` | Cómo lo mejoramos para Consejo de Juristas `v3` |
| :--- | :--- | :--- |
| **Navegación móvil** | `.apple-tab-bar` fija abajo con ícono + texto, conmutador `.tab-pane-mobile` y animación `fadeInTab`. | Aseguramos `100dvh` real en móvil (en `02-poc-look-and-feel` las 4 métricas quedaban fuera de las pestañas generando algo de scroll; en `v3` cada pestaña controla todo su alto para lograr **0% scroll real**). |
| **Estética visual** | Fondo `#f5f5f7`, tarjetas `#ffffff`, `.metric-card`, `.input-apple`, `.overlay-apple` y *tracking* `-0.02em`. | Adaptamos el azul `#0071e3` genérico a los tokens institucionales de tu marca (**azul profundo `#14283d`** y **dorado discreto `#c5a059`**) con la misma limpieza luminosa. |
| **Stack técnico** | Cero instalación, un único `index.html` autocontenido. | Reemplazamos Bootstrap 4.6 + AdminLTE + jQuery + SweetAlert2 por **Bootstrap 5.3 puro + Bootstrap Icons + JS nativo** y `0` estilos en línea. |

---

### Decisiones abiertas para tu orden de `v3` (`D2-01` y `D2-02`)

| Decisión y escenario común | Opción A y consecuencias | Opción B y consecuencias | Recomendación y condición que la cambiaría |
| :--- | :--- | :--- | :--- |
| **D2-01 · Cómo funciona la Pestaña 1 ("Ayuda") en el celular** (`H2-01`, `H2-03`)<br>*Escenario:* Pantalla móvil de `375×812 px` con `0% scroll global`. El usuario abre el sitio y debe entender al instante cómo pedir su orientación gratis o cotizar su caso. | **Formulario vivo en tarjeta blanca Apple con *Segmented Control* iOS (fiel a `02-poc-look-and-feel`):** En la Pestaña 1 ves el titular breve (*"¿Necesitas ayuda de un abogado hoy?"*), un selector tipo iOS (`Orientación gratis` \| `Cotizar caso`) y los campos compactos `.input-apple` listos para escribir y enviar ahí mismo (en *Cotizar* usa un paso compacto para no desbordar el alto).<br>• *Efecto:* Sensación inmediata de aplicación útil y viva desde el segundo 1; cero clics extra.<br>• *Riesgo:* En pantallas muy pequeñas (`iPhone SE 667px`) requiere campos muy compactos o scroll interno solo dentro de la tarjeta al abrir el teclado. | **Dos tarjetas de acción Apple en pantalla + formulario en *Bottom Sheet* iOS (`propuesta3_bottomsheet.png`):** La Pestaña 1 muestra el titular limpio, 2 tarjetas blancas protagonistas (*1. Orientación virtual gratis* y *2. Cotizar representación*) + 2 *Metric Cards* rápidas; al tocar cualquiera sube el *Bottom Sheet* con el formulario.<br>• *Efecto:* Garantiza aire visual generoso y `0% scroll` incluso en el celular más pequeño.<br>• *Riesgo:* Requiere 1 toque antes de empezar a escribir. | **Recomiendo Opción A**, porque replica exactamente lo que hizo ganador a `02-poc-look-and-feel`: abrir la app y tener la herramienta principal lista frente a ti dentro de una tarjeta blanca impecable.<br>**Condición de cambio:** Elegir **Opción B** si prefieres una pantalla inicial todavía más despejada y dejar toda escritura dentro de *Bottom Sheets*. |
| **D2-02 · Pestañas de la barra inferior `.apple-tab-bar`** (`H2-01`)<br>*Escenario:* Navegación inferior al alcance del pulgar en móvil (`< 992px`). | **3 pestañas limpias (igual que `02-poc-look-and-feel`):**<br>1. `Ayuda` (pedir orientación o cotizar)<br>2. `Áreas` (grilla `2×3` de los 6 temas + *Bottom Sheet* de casos)<br>3. `Respaldo` (*Metric Cards* + experiencias cortas + botón a las 4 reglas).<br>• *Efecto:* 33,3% de ancho táctil por botón; máxima simplicidad (KISS). | **4 pestañas separando las Reglas:**<br>`Ayuda` · `Áreas` · `Respaldo` · `Reglas`.<br>• *Efecto:* Las 4 reglas de gratuidad tienen su propia pestaña directa.<br>• *Riesgo:* Da el mismo peso visual a una advertencia legal que a pedir ayuda. | **Recomiendo Opción A (3 pestañas)**, porque mantiene el foco en ayudar y validar confianza sin saturar la barra inferior.<br>**Condición de cambio:** Elegir **Opción B** si para ti es prioritario que las *Reglas del consultorio* estén siempre visibles en la barra principal como en el menú de `regionaldeabogados`. |

---

## Estado de cierre documental y consolidación en `v3`

- **Orden del Decisor (`2026-11-27 22:20`):** Autorizó la construcción de `v3` (*"dame la v3"*), aplicando las opciones recomendadas (`D2-01: Opción A` y `D2-02: Opción A`).
- **Archivos anteriores preservados sin cambios:**
  - [v1/index.html](file:///c:/Dev/GitHub/pocs-lab/web/consejo-de-juristas/html/v1/index.html) (`SHA-256: 52DE32D9E711329545CF7B78842D04A483FE2FA7ADA38BA45A29D9EDF9CADE8A`)
  - [v2/index.html](file:///c:/Dev/GitHub/pocs-lab/web/consejo-de-juristas/html/v2/index.html) (`SHA-256: 1DD4B788D63269B0D83B74FD939E0A20B08C667B8F79199CE03A1FA651B356E9`)
- **Consolidado entregado (ajustado con metamorfosis Web + App luminosa Apple):** [v3/index.html](file:///c:/Dev/GitHub/pocs-lab/web/consejo-de-juristas/html/v3/index.html) (`SHA-256: BF735FF3A972BA115760458D3E13F5550EB7459C961B01E7721A55980D70FA65` · `53.546 bytes` · `1.326 líneas`).
- **Verificación contra cada ID:**
  - `H2-01`: Contenedor móvil `.cj-app-shell` con `height: 100dvh; overflow: hidden` y barra inferior `.apple-tab-bar` (`Ayuda` · `Áreas` · `Respaldo`) que conmuta vistas independientes con `0% scroll global`.
  - `H2-02`: Eliminado el bloque Hero oscuro; estética luminosa Apple (`#f5f5f7` + tarjetas `#ffffff`) con acentos ejecutivos en azul profundo (`#14283d`) y dorado discreto (`#b8924a`).
  - `H2-03`: `<footer>` oculto en móvil (`d-none d-lg-block`); la Pestaña 1 entrega la herramienta viva en sitio con *Segmented Control* estilo iOS (`Orientación gratis` | `Cotizar mi caso`).
  - `H2-04`: En escritorio (`≥ 992px`), `.apple-tab-bar` desaparece y el mismo DOM se despliega simultáneamente a 2 columnas (`col-lg-5` Ayuda fija + `col-lg-7` Especialidades y Respaldo).
  - `H2-05` y `H2-06`: Aplicados `.card-apple`, `.metric-card`, `.input-apple`, `.overlay-apple` con *blur*, curvas `cubic-bezier(0.16, 1, 0.3, 1)` y `0` estilos en línea sobre Bootstrap 5.3 puro.

### ADR-02 · Paradigma App-Shell `100dvh` con `Bottom Tab Bar` en móvil y vista multi-panel en escritorio (`v3`)

- **Contexto:** Aunque `v2` redujo el texto, mantenía scroll vertical de página y apariencia de sitio web tradicional en celular, inferior al estándar visual y ergonómico de `02-poc-look-and-feel`.
- **Decisión confirmada (Sr. Wolfan, `2026-11-27`):** Reemplazar el flujo web con scroll por un `App-Shell` móvil de `100dvh` (`overflow: hidden`) gobernado por un `.apple-tab-bar` de 3 pestañas (`Ayuda`, `Áreas`, `Respaldo`) sobre superficies blancas Apple, que en escritorio (`≥ 992px`) se transforma automáticamente en un tablero ejecutivo simultáneo de 2 columnas usando `display: contents` / Bootstrap 5.3 sin duplicar HTML.
- **Alternativas descartadas:** Micro-landing con scroll corto (`v2`, descartada por verse como web y no como app en celular) y dependencias antiguas del referente (Bootstrap 4.6 / AdminLTE / jQuery, reemplazadas por Bootstrap 5.3 + JS nativo).
- **Consecuencias:** En móvil se comporta como una aplicación nativa lista para migrar a `<ion-tab-bar>` sin scroll global, y en escritorio aprovecha toda la pantalla de un solo vistazo.

