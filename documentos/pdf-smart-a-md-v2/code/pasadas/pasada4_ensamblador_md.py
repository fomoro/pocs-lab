"""Pasada 4: Ensamblador estructural GFM a partir de geometría visual (Pasada 2) y OCR (Pasada 3)."""

from dataclasses import dataclass
import re
from statistics import median

import numpy as np

from pdf_smart_a_md_v2.contratos import (
    GrillaCasillas,
    LineaOcr,
    ResultadoPasadasHoja,
    ZonaVisual,
)

_MAPA_TITULO_A_UNIDAD = {
    "good memories": "Unit 1",
    "life in the city": "Unit 2",
    "making changes": "Unit 3",
    "have you ever tried it?": "Unit 4",
    "hit the road!": "Unit 5",
    "sure. no problem!": "Unit 6",
    "what's this for?": "Unit 7",
    "let's celebrate!": "Unit 8",
    "back to the future": "Unit 9",
    "i don't like working on weekends!": "Unit 10",
    "it's really worth seeing!": "Unit 11",
    "it's a long story.": "Unit 12",
    "that's entertainment!": "Unit 13",
    "now i get it!": "Unit 14",
    "i wouldn't have done that.": "Unit 15",
    "making excuses": "Unit 16",
}

_RE_CODIGO_MARGINAL = re.compile(r"\(?\b(?:VRB|T|SB)\s*[-:]?\s*\d+(?:/\d+)?\)?", re.IGNORECASE)
_RE_SELLO_CLASE = re.compile(r"^(?:Class|C\s+ass)\s+\d+$", re.IGNORECASE)
_RE_ARTEFACTO_FOTO = re.compile(r"^[-—–_=QqaA0oO()3c.,;:/\\|]{1,12}$")
_RE_SUBACTIVIDAD = re.compile(r"^([A-D])\s+(.+)$")
_RE_HABLANTE = re.compile(r"^((?:Friend\s*\d+|Friends|Agent|Student\s*[A-D]?|Speaker\s*\d+|[A-D])):\s*(.+)$")


@dataclass(frozen=True)
class _BloquePosicionado:
    y: float
    markdown: str


def _resolver_cabecera_h1(datos: ResultadoPasadasHoja) -> str:
    if datos.metodo_numero == "preliminar" or datos.identificador_preliminar:
        return f"# Preliminary · Sheet {datos.hoja_pdf}"
    uni = datos.unidad_pie.strip()
    if uni.lower() in _MAPA_TITULO_A_UNIDAD:
        uni = _MAPA_TITULO_A_UNIDAD[uni.lower()]
    if datos.pagina_libro is not None:
        return f"# {uni} · Page {datos.pagina_libro}" if uni else f"# Page {datos.pagina_libro}"
    return f"# Sheet {datos.hoja_pdf} (unnumbered)"


def _limpiar_linea_editorial(texto: str) -> str:
    t = _RE_CODIGO_MARGINAL.sub("", texto).strip()
    t = re.sub(r"\bCD\s*\d+\s*:\s*\d+\b", "", t, flags=re.IGNORECASE).strip()
    if re.fullmatch(r"\d{1,2}\.", t):
        return t
    if _RE_SELLO_CLASE.match(t) or _RE_ARTEFACTO_FOTO.match(t):
        return ""
    if len(t) <= 2 and not any(ch.isalnum() for ch in t):
        return ""
    return t


def _construir_tabla_grilla(
    grilla: GrillaCasillas,
    lineas: list[LineaOcr],
    usados: set[int],
) -> _BloquePosicionado | None:
    xs_col = grilla.columnas_x
    ys_fila = grilla.filas_y
    y_min_g = float(ys_fila[0])
    y_max_g = float(ys_fila[-1])
    x_primera_col = float(xs_col[0])
    x_ultima_col = float(xs_col[-1])

    # 1. Encabezados sobre cada columna de casillas
    encabezados: list[str] = []
    for idx_c, xc in enumerate(xs_col):
        cands = [
            (i, l)
            for i, l in enumerate(lineas)
            if i not in usados
            and (y_min_g - 115) <= l.y <= (y_min_g - 4)
            and abs((l.x + l.ancho * 0.45) - (xc + 15)) <= 75
        ]
        if cands:
            i_sel, l_sel = min(cands, key=lambda par: abs((par[1].x + par[1].ancho * 0.45) - (xc + 15)))
            usados.add(i_sel)
            limpio_h = re.sub(r"^[^A-Za-z]+", "", l_sel.texto).strip()
            encabezados.append(limpio_h or f"Col {idx_c + 1}")
        else:
            encabezados.append(f"Col {idx_c + 1}")

    # Descartar ruido OCR superpuesto a las propias casillas cuadradas
    for i, l in enumerate(lineas):
        if i in usados:
            continue
        if (y_min_g - 12) <= l.y <= (y_max_g + 42) and len(l.texto) <= 3:
            if any( abs(l.x - xc) <= 28 for xc in xs_col ):
                usados.add(i)

    # 2. Detectar si existe columna derecha de corrección (ej. pág. 11 'Joon was born in South Korea.')
    notas_derecha: dict[int, str] = {}
    for i, l in enumerate(lineas):
        if i in usados:
            continue
        if l.x >= x_ultima_col + 45 and (y_min_g - 18) <= l.y <= (y_max_g + 38):
            fila_cercana = min(range(len(ys_fila)), key=lambda r: abs((l.y + l.alto * 0.5) - (ys_fila[r] + 15)))
            if abs((l.y + l.alto * 0.5) - (ys_fila[fila_cercana] + 15)) <= 28:
                usados.add(i)
                notas_derecha[fila_cercana] = l.texto

    tiene_correccion = bool(notas_derecha)

    # 3. Emparejar etiquetas izquierdas por fila + posibles subtítulos de grupo (ej. 'Hudson Street apartment')
    nums_izq: dict[int, str] = {}
    textos_izq: dict[int, str] = {}
    candidatas_izq = [
        (i, l)
        for i, l in enumerate(lineas)
        if i not in usados
        and l.x < x_primera_col - 30
        and (y_min_g - 58) <= l.y <= (y_max_g + 36)
    ]

    grupos_intermedios: list[tuple[float, str]] = []
    for i, l in candidatas_izq:
        cy = l.y + l.alto * 0.5
        fila_idx = min(range(len(ys_fila)), key=lambda r: abs(cy - (ys_fila[r] + 16)))
        dist = abs(cy - (ys_fila[fila_idx] + 16))
        if dist <= 22:
            usados.add(i)
            if re.fullmatch(r"\d{1,2}\.?", l.texto):
                nums_izq[fila_idx] = l.texto.rstrip(".")
            else:
                prev = textos_izq.get(fila_idx, "")
                textos_izq[fila_idx] = f"{prev} {l.texto}".strip() if prev else l.texto
        elif l.y < ys_fila[-1]:
            usados.add(i)
            grupos_intermedios.append((l.y, l.texto))

    tiene_num_fila = len(nums_izq) >= max(3, len(ys_fila) // 2)
    filas_md: list[str] = []

    if tiene_num_fila:
        cols_hdr = ["#", "Statement", *encabezados] + (["Correction"] if tiene_correccion else [])
        align_hdr = ["---:", "---", *[":---:" for _ in encabezados]] + (["---"] if tiene_correccion else [])
    else:
        etiqueta_col0 = "Opinion" if any("opinion" in h.lower() for h in encabezados) or grupos_intermedios else "Item"
        cols_hdr = [etiqueta_col0, *encabezados] + (["Notes"] if tiene_correccion else [])
        align_hdr = ["---", *[":---:" for _ in encabezados]] + (["---"] if tiene_correccion else [])

    filas_md.append("| " + " | ".join(cols_hdr) + " |")
    filas_md.append("| " + " | ".join(align_hdr) + " |")

    grupos_ordenados = sorted(grupos_intermedios, key=lambda g: g[0])
    idx_g = 0
    total_cols_tabla = len(cols_hdr)

    for r_idx, y_f in enumerate(ys_fila):
        while idx_g < len(grupos_ordenados) and grupos_ordenados[idx_g][0] < y_f:
            celdas_grupo = [f"**{grupos_ordenados[idx_g][1]}**"] + [""] * (total_cols_tabla - 1)
            filas_md.append("| " + " | ".join(celdas_grupo) + " |")
            idx_g += 1

        marcas = ["☒" if c.marcada_impresa else "☐" for c in grilla.casillas[r_idx]]
        enunciado = textos_izq.get(r_idx, "")
        m_pref = re.match(r"^(\d{1,2})\.\s+(.+)$", enunciado)
        if m_pref and not nums_izq.get(r_idx):
            nums_izq[r_idx] = m_pref.group(1)
            enunciado = m_pref.group(2)

        if tiene_num_fila:
            fila_celdas = [nums_izq.get(r_idx, str(r_idx + 1)), enunciado, *marcas]
        else:
            fila_celdas = [enunciado, *marcas]
        if tiene_correccion:
            fila_celdas.append(notas_derecha.get(r_idx, ""))
        filas_md.append("| " + " | ".join(fila_celdas) + " |")

    return _BloquePosicionado(y=y_min_g - 20, markdown="\n".join(filas_md))


def _construir_banco_vocabulario(
    zona: ZonaVisual,
    lineas: list[LineaOcr],
    gris_pagina: np.ndarray | None,
    usados: set[int],
) -> _BloquePosicionado | None:
    items: list[str] = []
    for i, l in enumerate(lineas):
        if i in usados:
            continue
        cy = l.y + l.alto * 0.5
        if zona.y <= cy <= (zona.y + zona.alto) and zona.x <= l.x <= (zona.x + zona.ancho):
            usados.add(i)
            txt = l.texto.strip()
            tiene_check = txt.startswith("✓")
            if not tiene_check and gris_pagina is not None:
                # Revisar si hay un chulo negro impreso justo a la izquierda de la palabra (ej. '✓ family gatherings')
                alto_g, ancho_g = gris_pagina.shape
                x1 = max(0, int(l.x) - 28)
                x2 = max(0, int(l.x) - 3)
                y1 = max(0, int(l.y) - 2)
                y2 = min(alto_g, int(l.y + l.alto) + 2)
                if x2 > x1 and y2 > y1 and int((gris_pagina[y1:y2, x1:x2] < 95).sum()) >= 14:
                    tiene_check = True
            if tiene_check and not txt.startswith("✓"):
                txt = f"✓ {txt}"
            items.append((re.sub(r"^✓\s*", "", txt).lower(), txt))

    if len(items) < 3:
        return None
    items.sort(key=lambda par: par[0])
    md = ["| Words |", "| --- |", *[f"| { val } |" for _, val in items]]
    return _BloquePosicionado(y=float(zona.y), markdown="\n".join(md))


def _construir_tabla_barra_columnas(
    zona: ZonaVisual,
    lineas: list[LineaOcr],
    zonas_todas: tuple[ZonaVisual, ...],
    usados: set[int],
) -> _BloquePosicionado | None:
    encabezados = [
        (i, l)
        for i, l in enumerate(lineas)
        if i not in usados and (zona.y - 8) <= (l.y + l.alto * 0.5) <= (zona.y + zona.alto + 8)
    ]
    if len(encabezados) < 2:
        return None
    encabezados.sort(key=lambda par: par[1].x)
    for i, _ in encabezados:
        usados.add(i)

    # Buscar el límite inferior (siguiente insignia de sección o +240px)
    siguientes_y = [
        z.y for z in zonas_todas if z.tipo in ("insignia_seccion", "cinta_morada") and z.y > zona.y + zona.alto
    ]
    y_lim = float(min(siguientes_y)) - 12 if siguientes_y else float(zona.y + zona.alto + 240)

    cols_x = [l.x for _, l in encabezados]
    celdas_col: list[list[str]] = [[] for _ in encabezados]
    for i, l in enumerate(lineas):
        if i in usados:
            continue
        if (zona.y + zona.alto) < l.y < y_lim and zona.x <= l.x <= (zona.x + zona.ancho):
            usados.add(i)
            c_idx = min(range(len(cols_x)), key=lambda c: abs(l.x - cols_x[c]))
            celdas_col[c_idx].append(l.texto)

    n_ejemplos = max((len(c) for c in celdas_col), default=0)
    total_filas = max(4, n_ejemplos + 3)
    filas_md = [
        "| " + " | ".join(l.texto for _, l in encabezados) + " |",
        "| " + " | ".join("---" for _ in encabezados) + " |",
    ]
    for r in range(total_filas):
        vals = [celdas_col[c][r] if r < len(celdas_col[c]) else "" for c in range(len(encabezados))]
        filas_md.append("| " + " | ".join(vals) + " |")
    return _BloquePosicionado(y=float(zona.y), markdown="\n".join(filas_md))


def _construir_fichas_personas(
    lineas: list[LineaOcr],
    usados: set[int],
) -> list[_BloquePosicionado]:
    """Detecta tarjetas repetidas 'First name: / Country: / Other:' (ej. pág. 11 ej. 4) y arma tabla GFM."""
    anclas = [
        (i, l)
        for i, l in enumerate(lineas)
        if i not in usados and l.texto.lower().startswith("first name:")
    ]
    if len(anclas) < 2:
        return []

    # Ordenar por fila visual (~250px) y luego por X (1=izq-arriba, 2=der-arriba, 3=izq-abajo, 4=der-abajo)
    anclas.sort(key=lambda par: (round(par[1].y / 240.0), par[1].x))
    tarjetas: list[tuple[str, str, str, str]] = []
    y_inicio = min(l.y for _, l in anclas)

    for idx_t, (i_fn, l_fn) in enumerate(anclas, start=1):
        usados.add(i_fn)
        x_base = l_fn.x
        y_base = l_fn.y
        nombre = l_fn.texto.split(":", 1)[1].strip()
        pais = ""
        otro = ""
        num_ficha = str(idx_t)

        # Consumir etiquetas y valores dentro de la celda de esta ficha
        cercanas = [
            (i, l)
            for i, l in enumerate(lineas)
            if i not in usados
            and (x_base - 110) <= l.x <= (x_base + 330)
            and (y_base - 25) <= l.y <= (y_base + 340)
        ]
        cercanas.sort(key=lambda par: par[1].y)
        campo_activo = "fn"
        for i_c, l_c in cercanas:
            t_c = l_c.texto.strip()
            bajo = t_c.lower()
            if l_c.x < x_base - 25 and re.fullmatch(r"\d", t_c):
                num_ficha = t_c
                usados.add(i_c)
            elif bajo.startswith("country:"):
                campo_activo = "country"
                resto = t_c.split(":", 1)[1].strip()
                if resto:
                    pais = resto
                usados.add(i_c)
            elif bajo.startswith("other:"):
                campo_activo = "other"
                resto = t_c.split(":", 1)[1].strip()
                if resto:
                    otro = resto
                usados.add(i_c)
            elif bajo.startswith("first name:"):
                continue
            else:
                if campo_activo == "fn" and not nombre and l_c.y < y_base + 95:
                    nombre = t_c
                    usados.add(i_c)
                elif campo_activo == "country" and not pais and l_c.y < y_base + 215:
                    pais = t_c
                    usados.add(i_c)
                elif campo_activo == "other" and not otro and l_c.y < y_base + 340:
                    otro = t_c
                    usados.add(i_c)

        tarjetas.append((num_ficha, nombre, pais, otro))

    filas_md = [
        "| Person | First name | Country | Other |",
        "| --- | --- | --- | --- |",
        *[f"| {n} | {fn} | {co} | {ot} |" for n, fn, co, ot in tarjetas],
    ]
    return [_BloquePosicionado(y=y_inicio, markdown="\n".join(filas_md))]


def _construir_lista_pareada_dos_columnas(
    lineas: list[LineaOcr],
    ancho_pag: int,
    usados: set[int],
) -> list[_BloquePosicionado]:
    """Empareja líneas numeradas 1..K a la izquierda frente a (K+1)..2K a la derecha (ej. pág. 38 ej. 7A)."""
    re_num = re.compile(r"^(\d{1,2})\.(?:\s*(.*))?$")
    cands: list[tuple[int, int, str, LineaOcr]] = []
    for i, l in enumerate(lineas):
        if i in usados:
            continue
        m = re_num.match(l.texto.strip())
        if m:
            cands.append((int(m.group(1)), i, (m.group(2) or "").strip(), l))

    izq = sorted([c for c in cands if c[3].x < ancho_pag * 0.38], key=lambda c: c[0])
    der = sorted([c for c in cands if c[3].x >= ancho_pag * 0.48], key=lambda c: c[0])
    if len(izq) < 2 or len(izq) != len(der):
        return []
    k = len(izq)
    if [c[0] for c in izq] != list(range(1, k + 1)) or [c[0] for c in der] != list(range(k + 1, 2 * k + 1)):
        return []
    if abs(izq[0][3].y - der[0][3].y) > 45:
        return []

    for _, i_orig, _, _ in izq + der:
        usados.add(i_orig)

    filas_md = [
        f"| Questions (1–{k}) | Questions ({k + 1}–{2 * k}) |",
        "| --- | --- |",
    ]
    for c_i, c_d in zip(izq, der):
        t_i = f"{c_i[0]}. {c_i[2]}".strip()
        t_d = f"{c_d[0]}. {c_d[2]}".strip()
        filas_md.append(f"| {t_i} | {t_d} |")
    return [_BloquePosicionado(y=izq[0][3].y, markdown="\n".join(filas_md))]


def _fusionar_lineas_banda(lineas: list[LineaOcr], ancho_pag: int) -> list[LineaOcr]:
    """Une fragmentos horizontales cercanos respetando columnas múltiples si existen."""
    if not lineas:
        return []
    if len(lineas) >= 8:
        estrechas = [l for l in lineas if l.ancho < ancho_pag * 0.38]
        clusters: list[list[LineaOcr]] = []
        for lin in sorted(estrechas, key=lambda l: l.x):
            colocado = False
            for cl in clusters:
                x_med = median([i.x for i in cl])
                x_max = max(i.x + i.ancho for i in cl)
                solapa = min(x_max, lin.x + lin.ancho) - max(x_med, lin.x)
                if abs(lin.x - x_med) <= ancho_pag * 0.055 or solapa > ancho_pag * 0.04:
                    cl.append(lin)
                    colocado = True
                    break
            if not colocado:
                clusters.append([lin])
        principales = [c for c in clusters if len(c) >= 5]
        if len(principales) >= 2:
            principales.sort(key=lambda c: median([i.x for i in c]))
            ids_p = {id(i) for c in principales for i in c}
            for lin in lineas:
                if id(lin) not in ids_p:
                    mejor = min(principales, key=lambda c: abs(lin.x - median([i.x for i in c])))
                    mejor.append(lin)
            salida_col: list[LineaOcr] = []
            for col in principales:
                salida_col.extend(_fusionar_misma_fila_simple(col, ancho_pag))
            return salida_col
    return _fusionar_misma_fila_simple(lineas, ancho_pag)


def _fusionar_misma_fila_simple(lineas: list[LineaOcr], ancho_pag: int) -> list[LineaOcr]:
    ordenadas = sorted(lineas, key=lambda l: (l.y + l.alto * 0.5, l.x))
    filas: list[list[LineaOcr]] = []
    for lin in ordenadas:
        cy = lin.y + lin.alto * 0.5
        asignada = False
        for fila in reversed(filas[-4:]):
            ref = fila[-1]
            if abs(cy - (ref.y + ref.alto * 0.5)) <= min(lin.alto, ref.alto) * 0.55:
                fila.append(lin)
                asignada = True
                break
        if not asignada:
            filas.append([lin])

    unidas: list[LineaOcr] = []
    for fila in filas:
        fila.sort(key=lambda l: l.x)
        act = fila[0]
        for sig in fila[1:]:
            gap = sig.x - (act.x + act.ancho)
            if gap <= ancho_pag * 0.06:
                nx = min(act.x, sig.x)
                ny = min(act.y, sig.y)
                nx2 = max(act.x + act.ancho, sig.x + sig.ancho)
                ny2 = max(act.y + act.alto, sig.y + sig.alto)
                sep = " · " if act.texto.isupper() and not sig.texto.isupper() and gap > ancho_pag * 0.012 else " "
                act = LineaOcr(f"{act.texto}{sep}{sig.texto}", nx, ny, nx2 - nx, ny2 - ny)
            else:
                unidas.append(act)
                act = sig
        unidas.append(act)
    return unidas


def ensamblar_markdown_hoja(
    datos: ResultadoPasadasHoja,
    gris_pagina: np.ndarray | None = None,
) -> str:
    """Construye el documento GFM combinando zonas visuales, grillas ☐ y líneas OCR."""
    if datos.markdown_directo is not None:
        return datos.markdown_directo

    cabecera_h1 = _resolver_cabecera_h1(datos)
    limite_pie = datos.alto_pagina * 0.942

    lineas_limpias: list[LineaOcr] = []
    for lin in datos.lineas:
        if (lin.y + lin.alto * 0.6) >= limite_pie:
            continue
        t = _limpiar_linea_editorial(lin.texto)
        if t:
            lineas_limpias.append(LineaOcr(t, lin.x, lin.y, lin.ancho, lin.alto))

    if not lineas_limpias and not datos.grillas_casillas:
        return f"{cabecera_h1}\n"

    usados: set[int] = set()
    bloques_estructurados: list[_BloquePosicionado] = []

    # 1. Extraer tablas de casillas ☐
    for grilla in datos.grillas_casillas:
        b_g = _construir_tabla_grilla(grilla, lineas_limpias, usados)
        if b_g is not None:
            bloques_estructurados.append(b_g)

    # 2. Extraer bancos de vocabulario y tablas de barra
    for z in datos.zonas_visuales:
        if z.tipo == "caja_vocabulario":
            b_v = _construir_banco_vocabulario(z, lineas_limpias, gris_pagina, usados)
            if b_v is not None:
                bloques_estructurados.append(b_v)
        elif z.tipo == "barra_tabla_verde":
            b_t = _construir_tabla_barra_columnas(z, lineas_limpias, datos.zonas_visuales, usados)
            if b_t is not None:
                bloques_estructurados.append(b_t)

    # 3. Extraer fichas repetidas de personas y listas pareadas 1..K frente a K+1..2K
    bloques_estructurados.extend(_construir_fichas_personas(lineas_limpias, usados))
    bloques_estructurados.extend(_construir_lista_pareada_dos_columnas(lineas_limpias, datos.ancho_pagina, usados))

    # 4. Separar globos de ilustración en el tercio derecho cuando conviven con diálogo a la izquierda
    lineas_dialogo_izq = [
        l for i, l in enumerate(lineas_limpias) if i not in usados and _RE_HABLANTE.match(l.texto)
    ]
    globos_derecha: list[LineaOcr] = []
    if lineas_dialogo_izq:
        y_min_d = min(l.y for l in lineas_dialogo_izq) - 120
        y_max_d = max(l.y for l in lineas_dialogo_izq) + 80
        for i, l in enumerate(lineas_limpias):
            if i not in usados and l.x > datos.ancho_pagina * 0.58 and y_min_d <= l.y <= y_max_d:
                usados.add(i)
                globos_derecha.append(l)

    if globos_derecha:
        # Agrupar por cercanía en X cada globo individual antes de ordenar de izquierda a derecha
        cols_globo: list[list[LineaOcr]] = []
        for g in sorted(globos_derecha, key=lambda item: (item.x, item.y)):
            asignado = False
            for cg in cols_globo:
                if abs(g.x - cg[0].x) <= 42 and abs(g.y - cg[-1].y) <= 65:
                    cg.append(g)
                    asignado = True
                    break
            if not asignado:
                cols_globo.append([g])
        cols_globo.sort(key=lambda cg: cg[0].x)
        frases_globo = [" ".join(x.texto for x in sorted(cg, key=lambda i: i.y)).strip() for cg in cols_globo]
        if frases_globo:
            md_globos = (
                "| " + " | ".join(frases_globo) + " |\n"
                "| " + " | ".join("---" for _ in frases_globo) + " |"
            )
            bloques_estructurados.append(_BloquePosicionado(y=max(l.y for l in lineas_dialogo_izq) + 90, markdown=md_globos))

    # 5. Procesar flujo restante (secciones, cintas, píldoras naranjas, prosa y diálogos)
    restantes = [l for i, l in enumerate(lineas_limpias) if i not in usados]
    fusionadas = _fusionar_lineas_banda(restantes, datos.ancho_pagina)

    insignias = [z for z in datos.zonas_visuales if z.tipo == "insignia_seccion"]
    pildoras = [z for z in datos.zonas_visuales if z.tipo == "pildora_actividad" and z.etiqueta]
    cintas = [z for z in datos.zonas_visuales if z.tipo == "cinta_morada"]
    tiene_titulo_heroe = any(l.alto >= 68 for l in fusionadas)

    pildoras_usadas: set[int] = set()
    insignias_usadas: set[int] = set()

    items_flujo: list[_BloquePosicionado] = list(bloques_estructurados)
    parrafo: list[str] = []
    y_parrafo = 0.0
    prev_parrafo_y = 0.0
    modo_cita = False
    ultimo_hablante_y = -999.0

    def volcar_parrafo() -> None:
        nonlocal parrafo
        if parrafo:
            items_flujo.append(_BloquePosicionado(y=y_parrafo, markdown=" ".join(parrafo)))
            parrafo = []

    for lin in fusionadas:
        txt = lin.texto.strip()
        cy = lin.y + lin.alto * 0.5

        # Verificar si cae en cinta morada ('Preview', 'Follow-up', 'Watch the video')
        en_cinta = any((z.y - 10) <= cy <= (z.y + z.alto + 10) for z in cintas)
        if en_cinta or txt.lower() in ("preview", "follow-up", "watch the video"):
            volcar_parrafo()
            modo_cita = False
            nivel = "###" if tiene_titulo_heroe and txt.lower() == "preview" else "##"
            items_flujo.append(_BloquePosicionado(y=lin.y, markdown=f"{nivel} {txt}"))
            continue

        # Título héroe grande de apertura (ej. 'What do you miss most?')
        if lin.alto >= 68 and len(txt) <= 70:
            volcar_parrafo()
            modo_cita = False
            items_flujo.append(_BloquePosicionado(y=lin.y, markdown=f"## {txt}"))
            continue

        # Verificar si se alinea con una insignia azul cuadrada de sección [1..12]
        idx_ins = next(
            (
                idx_z
                for idx_z, z in enumerate(insignias)
                if idx_z not in insignias_usadas and abs(cy - (z.y + z.alto * 0.5)) <= 36
            ),
            None,
        )
        if idx_ins is not None:
            volcar_parrafo()
            modo_cita = False
            insignias_usadas.add(idx_ins)
            num_sec = insignias[idx_ins].etiqueta
            if tiene_titulo_heroe or any(z.y < lin.y for z in cintas if z.y < 120):
                # Subsección bajo unidad de video: ### 1 · Culture / ### 4 · Get the picture
                partes = txt.split(" · ", 1)
                titulo_norm = partes[0].capitalize() + (f" · {partes[1]}" if len(partes) > 1 else "")
                pref = f"{num_sec} · " if num_sec else ""
                items_flujo.append(_BloquePosicionado(y=lin.y, markdown=f"### {pref}{titulo_norm}"))
            else:
                pref = f"{num_sec}. " if num_sec else ""
                items_flujo.append(_BloquePosicionado(y=lin.y, markdown=f"## {pref}{txt}"))
            continue

        # Verificar píldora naranja en la misma fila (PAIR WORK / GROUP WORK)
        idx_pil = next(
            (
                idx_p
                for idx_p, z in enumerate(pildoras)
                if idx_p not in pildoras_usadas and abs(cy - (z.y + z.alto * 0.5)) <= 26
            ),
            None,
        )
        m_sub = _RE_SUBACTIVIDAD.match(txt) if lin.x < datos.ancho_pagina * 0.24 else None
        if m_sub:
            volcar_parrafo()
            modo_cita = False
            letra, resto = m_sub.group(1), m_sub.group(2).strip()
            if idx_pil is not None:
                pildoras_usadas.add(idx_pil)
                dinamica = pildoras[idx_pil].etiqueta
                items_flujo.append(_BloquePosicionado(y=lin.y - 2, markdown=f"### {letra} · {dinamica}"))
                parrafo = [resto]
                y_parrafo = lin.y + 1
                prev_parrafo_y = lin.y
            elif "?" in resto and not resto.endswith("?"):
                preg, cola = resto.split("?", 1)
                items_flujo.append(_BloquePosicionado(y=lin.y - 2, markdown=f"### {letra} · {preg.strip()}?"))
                parrafo = [cola.strip()]
                y_parrafo = lin.y + 1
                prev_parrafo_y = lin.y
            else:
                items_flujo.append(_BloquePosicionado(y=lin.y - 2, markdown=f"### {letra} · {resto}"))
            continue

        if idx_pil is not None:
            volcar_parrafo()
            pildoras_usadas.add(idx_pil)
            dinamica = pildoras[idx_pil].etiqueta
            if dinamica == "Group work" and lin.x > datos.ancho_pagina * 0.25:
                items_flujo.append(_BloquePosicionado(y=lin.y - 2, markdown=f"### B · {dinamica}"))
                parrafo = [txt]
                y_parrafo = lin.y + 1
                prev_parrafo_y = lin.y
            else:
                parrafo = [f"**{dinamica}.** {txt}"]
                y_parrafo = lin.y
                prev_parrafo_y = lin.y
            continue

        # Énfasis inicial de consigna de video ('Watch the video with the sound off. Where...')
        if txt.lower().startswith("watch the video with the sound off."):
            volcar_parrafo()
            partes_v = txt.split(".", 1)
            resto_v = partes_v[1].strip() if len(partes_v) > 1 else ""
            linea_v = f"**{partes_v[0]}.**" + (f" {resto_v}" if resto_v else "")
            items_flujo.append(_BloquePosicionado(y=lin.y, markdown=linea_v))
            continue

        if txt.lower() == "start like this:":
            volcar_parrafo()
            modo_cita = True
            items_flujo.append(_BloquePosicionado(y=lin.y, markdown="Start like this:"))
            continue

        m_hab = _RE_HABLANTE.match(txt)
        if m_hab:
            volcar_parrafo()
            hab, dicho = m_hab.group(1), m_hab.group(2).strip()
            dicho = dicho.rstrip(",") + ("." if dicho.endswith(",") else "")
            pref_h = "> " if modo_cita else "- "
            items_flujo.append(_BloquePosicionado(y=lin.y, markdown=f"{pref_h}**{hab}:** {dicho}"))
            ultimo_hablante_y = lin.y
            continue

        # Continuación sangrada de un turno de hablante inmediatamente superior
        if items_flujo and (lin.y - ultimo_hablante_y) <= 46 and lin.x > datos.ancho_pagina * 0.18:
            prev_blk = items_flujo[-1]
            if prev_blk.markdown.startswith(("> **", "- **")):
                extra = txt.rstrip(",") + ("." if txt.endswith(",") else "")
                items_flujo[-1] = _BloquePosicionado(y=prev_blk.y, markdown=f"{prev_blk.markdown} {extra}")
                ultimo_hablante_y = lin.y
                continue

        if not parrafo:
            y_parrafo = lin.y
        elif (lin.y - prev_parrafo_y) > 48:
            volcar_parrafo()
            y_parrafo = lin.y
        parrafo.append(txt)
        prev_parrafo_y = lin.y

    volcar_parrafo()
    items_flujo.sort(key=lambda b: b.y)

    # Compactar líneas consecutivas de cita '>' o lista '- **' sin líneas en blanco intermedias
    salida_lineas: list[str] = [cabecera_h1, ""]
    for idx_b, blk in enumerate(items_flujo):
        md = blk.markdown.strip()
        if not md:
            continue
        if salida_lineas and len(salida_lineas) >= 2:
            anterior = salida_lineas[-2]
            if (md.startswith("> ") and anterior.startswith("> ")) or (
                md.startswith("- **") and anterior.startswith("- **")
            ):
                salida_lineas.pop()  # quitar línea en blanco para agrupar bloque de diálogo/roles
        salida_lineas.append(md)
        salida_lineas.append("")

    texto_final = "\n".join(salida_lineas).strip() + "\n"
    return re.sub(r"\n{3,}", "\n\n", texto_final)
