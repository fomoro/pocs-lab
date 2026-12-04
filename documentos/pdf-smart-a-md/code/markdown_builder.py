"""Reconstrucción espacial de columnas, jerarquía y limpieza Markdown para libros Smart."""

import re
from statistics import median

from pdf_smart_a_md.contratos import LineaOcr, ResultadoOcrHoja

_RE_CODIGO_MARGINAL = re.compile(r"\(?\b(?:VRB|T)\s*-\s*\d+(?:/\d+)?\)?", re.IGNORECASE)
_RE_BASURA_RAYAS = re.compile(r"(?:_[A-Za-z0-9]{1,4}|[A-Za-z]?_[ÖöÄäÜü_]+|^[•◦·_—–-]{1,4}$|^\[[a-h]\]$)")
_RE_CHULO_RUIDO = re.compile(r"^(?:v/|s/|u(?=(?:salt|sugar|oil|butter|flour)\b)|v\s+(?=[a-z]))", re.IGNORECASE)
_RE_ITEM_LISTA = re.compile(r"^(?:[A-D]:|\d{1,2}\.|[a-f]\.)\s+")
_RE_PARRAFO_NUM = re.compile(r"^[1-9]\s+[A-Z]")
_RE_SECCION_NUM = re.compile(r"^\d{1,2}\s+[A-Z][A-Z\s'&?-]{2,}")
_RE_ENCABEZADO_FIJO = re.compile(
    r"^(?:C\s*ass\s+\d+|Class\s+\d+|E\s+Follow-up|Preview|Follow-up|GRAMMAR\s+FOCUS|SNAPSHOT|CONVERSATION|PRONUNCIATION|LISTENING|READING|WRITING|WORD\s+POWER|PERSPECTIVES|INTERCHANGE\b|HOW\s*ABOUT\s*YOU\??)",
    re.IGNORECASE,
)


def limpiar_texto_linea(texto: str) -> str:
    """Depura artefactos de OCR sobre rayas, chulos y códigos marginales."""
    t = _RE_CODIGO_MARGINAL.sub("", texto)
    t = re.sub(r"^C\s+ass\s+(\d+)", r"Class \1", t.strip())
    t = re.sub(r"^E\s+Follow-up\b", "Follow-up", t)
    t = re.sub(r"^O\s+([A-C]\s+Listen\b)", r"\1", t)
    t = re.sub(r"^HOWABOUTYOU\?", "HOW ABOUT YOU?", t)
    t = _RE_CHULO_RUIDO.sub("", t.strip())
    palabras = [p for p in t.split() if not _RE_BASURA_RAYAS.search(p)]
    limpio = " ".join(palabras).strip()
    if limpio in {"ST", "DUNT", "ooo", "0000", "OIL", "FLOUR", "Flour", "Quick", "s."}:
        return ""
    if len(limpio) == 1 and not limpio.isalnum():
        return ""
    return limpio


def _fusionar_misma_fila(
    lineas: list[LineaOcr], ancho_pag: int, insertar_raya_hueco: bool = False
) -> list[LineaOcr]:
    """Une fragmentos de una misma fila visual."""
    if not lineas:
        return []

    ordenadas = sorted(lineas, key=lambda l: (l.y + l.alto * 0.5, l.x))
    filas: list[list[LineaOcr]] = []
    for lin in ordenadas:
        cy = lin.y + lin.alto * 0.5
        colocada = False
        for fila in reversed(filas[-4:]):
            ref = fila[-1]
            ref_cy = ref.y + ref.alto * 0.5
            if abs(cy - ref_cy) <= min(lin.alto, ref.alto) * 0.55:
                fila.append(lin)
                colocada = True
                break
        if not colocada:
            filas.append([lin])

    fusionadas: list[LineaOcr] = []
    for fila in filas:
        fila.sort(key=lambda l: l.x)
        actual = fila[0]
        for sig in fila[1:]:
            gap = sig.x - (actual.x + actual.ancho)
            if gap <= ancho_pag * 0.04:
                sep = " "
            elif insertar_raya_hueco and gap <= ancho_pag * 0.32:
                sep = " _____ "
            else:
                fusionadas.append(actual)
                actual = sig
                continue

            nx = min(actual.x, sig.x)
            ny = min(actual.y, sig.y)
            nx2 = max(actual.x + actual.ancho, sig.x + sig.ancho)
            ny2 = max(actual.y + actual.alto, sig.y + sig.alto)
            actual = LineaOcr(
                texto=f"{actual.texto}{sep}{sig.texto}",
                x=nx,
                y=ny,
                ancho=nx2 - nx,
                alto=ny2 - ny,
            )
        fusionadas.append(actual)

    return fusionadas


def _ordenar_banda_posible_multicolumna(
    banda: list[LineaOcr], ancho_pag: int
) -> list[LineaOcr]:
    """Detecta columnas reales ANTES de fusionar filas para no cruzar callejones entre columnas."""
    if len(banda) >= 8:
        # Agrupar líneas estrechas (< 38% del ancho) por solapamiento estricto en X
        estrechas = [l for l in banda if l.ancho < ancho_pag * 0.38]
        clusters: list[list[LineaOcr]] = []
        for lin in sorted(estrechas, key=lambda l: l.x):
            asignado = False
            for cl in clusters:
                x_med = median([i.x for i in cl])
                x_max = max(i.x + i.ancho for i in cl)
                solapa = min(x_max, lin.x + lin.ancho) - max(x_med, lin.x)
                if abs(lin.x - x_med) <= ancho_pag * 0.055 or solapa > ancho_pag * 0.04:
                    cl.append(lin)
                    asignado = True
                    break
            if not asignado:
                clusters.append([lin])

        principales = [c for c in clusters if len(c) >= 5]
        if len(principales) >= 2:
            principales.sort(key=lambda c: median([i.x for i in c]))
            ids_usados = {id(i) for c in principales for i in c}
            for lin in banda:
                if id(lin) not in ids_usados:
                    mejor_c = min(
                        principales,
                        key=lambda c: abs(lin.x - median([i.x for i in c])),
                    )
                    mejor_c.append(lin)

            salida_cols: list[LineaOcr] = []
            for col in principales:
                col_fusionada = _fusionar_misma_fila(col, ancho_pag, insertar_raya_hueco=False)
                col_fusionada.sort(key=lambda l: (l.y, l.x))
                salida_cols.extend(col_fusionada)
            return salida_cols

    fusionadas = _fusionar_misma_fila(banda, ancho_pag, insertar_raya_hueco=True)
    return sorted(fusionadas, key=lambda l: (round(l.y / 14.0), l.x))


def ordenar_lineas_pagina(
    lineas: tuple[LineaOcr, ...], ancho_pag: int, alto_pag: int
) -> list[LineaOcr]:
    """Filtra pie de página y ordena líneas respetando bloques anchos y columnas."""
    utiles: list[LineaOcr] = []
    limite_pie = alto_pag * 0.922
    for lin in lineas:
        if (lin.y + lin.alto * 0.6) >= limite_pie:
            continue
        limpio = limpiar_texto_linea(lin.texto)
        if not limpio:
            continue
        utiles.append(
            LineaOcr(
                texto=limpio,
                x=lin.x,
                y=lin.y,
                ancho=lin.ancho,
                alto=lin.alto,
            )
        )

    if not utiles:
        return []

    utiles.sort(key=lambda l: (l.y, l.x))

    resultado: list[LineaOcr] = []
    banda_estrecha: list[LineaOcr] = []
    banda_ancha: list[LineaOcr] = []
    umbral_ancho = ancho_pag * 0.42

    for lin in utiles:
        if lin.ancho >= umbral_ancho:
            if banda_estrecha:
                resultado.extend(_ordenar_banda_posible_multicolumna(banda_estrecha, ancho_pag))
                banda_estrecha = []
            banda_ancha.append(lin)
        else:
            if banda_ancha:
                resultado.extend(_fusionar_misma_fila(banda_ancha, ancho_pag, insertar_raya_hueco=True))
                banda_ancha = []
            banda_estrecha.append(lin)

    if banda_ancha:
        resultado.extend(_fusionar_misma_fila(banda_ancha, ancho_pag, insertar_raya_hueco=True))
    if banda_estrecha:
        resultado.extend(_ordenar_banda_posible_multicolumna(banda_estrecha, ancho_pag))

    return resultado


def construir_markdown_hoja(ocr: ResultadoOcrHoja) -> str:
    """Convierte las líneas ordenadas de una hoja en un documento Markdown limpio."""
    if ocr.pagina_libro is not None:
        cabecera = f"# Página {ocr.pagina_libro}"
        if ocr.unidad_pie:
            cabecera = f"{cabecera} · {ocr.unidad_pie}"
    else:
        cabecera = f"# Hoja PDF {ocr.hoja_pdf} (sin número detectado)"

    lineas = ordenar_lineas_pagina(ocr.lineas, ocr.ancho_pagina, ocr.alto_pagina)
    if not lineas:
        return f"{cabecera}\n"

    altos = [l.alto for l in lineas if len(l.texto) >= 4]
    alto_base = median(altos) if altos else 24.0

    bloques: list[str] = [cabecera, ""]
    parrafo_actual: list[str] = []
    prev_lin: LineaOcr | None = None

    def cerrar_parrafo() -> None:
        nonlocal parrafo_actual
        if parrafo_actual:
            unido = ""
            for frag in parrafo_actual:
                if unido.endswith("-") and frag and frag[0].islower():
                    unido = unido[:-1] + frag
                else:
                    unido = f"{unido} {frag}".strip() if unido else frag
            bloques.append(unido)
            bloques.append("")
            parrafo_actual = []

    for lin in lineas:
        txt = lin.texto.strip()
        es_titulo_grande = lin.alto >= alto_base * 1.65 and len(txt) <= 65
        es_seccion = bool(_RE_SECCION_NUM.match(txt) or _RE_ENCABEZADO_FIJO.match(txt))
        es_item = bool(_RE_ITEM_LISTA.match(txt))
        es_inicio_parrafo_num = bool(_RE_PARRAFO_NUM.match(txt)) and not es_seccion

        salto_columna_o_bloque = es_inicio_parrafo_num
        if prev_lin is not None and not salto_columna_o_bloque:
            # Si cambia a otra columna (solo cuando salta fuerte en X, no cuando es continuación tras un punto)
            if abs(lin.x - prev_lin.x) > ocr.ancho_pagina * 0.20 and lin.y < prev_lin.y:
                salto_columna_o_bloque = True
            elif (lin.y - (prev_lin.y + prev_lin.alto)) > alto_base * 1.25:
                salto_columna_o_bloque = True

        if es_titulo_grande:
            cerrar_parrafo()
            bloques.append(f"## {txt}")
            bloques.append("")
        elif es_seccion and len(txt) <= 80:
            cerrar_parrafo()
            bloques.append(f"### {txt}")
            bloques.append("")
        elif es_item:
            cerrar_parrafo()
            bloques.append(f"- {txt}")
        else:
            if salto_columna_o_bloque:
                cerrar_parrafo()
            # Si el bloque anterior era lista sin espacio vacío, abrir línea en blanco antes de párrafo
            if bloques and bloques[-1].startswith("- ") and not parrafo_actual:
                bloques.append("")
            parrafo_actual.append(txt)

        prev_lin = lin

    cerrar_parrafo()
    texto_final = "\n".join(bloques).strip() + "\n"
    return re.sub(r"\n{3,}", "\n\n", texto_final)
