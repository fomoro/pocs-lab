"""Pasada 2: Segmentación geométrica y cromática de insignias, cintas, cajas y grillas ☐."""

from pathlib import Path
import re
from statistics import median

import numpy as np
from PIL import Image, ImageFilter

from pdf_smart_a_md_v2.contratos import CasillaDetectada, GrillaCasillas, ZonaVisual
from pdf_smart_a_md_v2.pasadas.pasada1_serie_paginas import agrupar_runs
from pdf_smart_a_md_v2.winrt_ocr import crear_lienzo_anclado, ejecutar_ocr_texto


def _suma_rect(ii: np.ndarray, x1: np.ndarray | int, y1: np.ndarray | int, x2: np.ndarray | int, y2: np.ndarray | int):
    return ii[y2, x2] - ii[y1, x2] - ii[y2, x1] + ii[y1, x1]


def _extraer_cajas_mascara(
    mascara: np.ndarray,
    min_w: int,
    max_w: int,
    min_h: int,
    max_h: int,
    min_densidad: float = 0.42,
    gap_y: int = 4,
    gap_x: int = 6,
) -> list[tuple[int, int, int, int]]:
    """Extrae cajas conectadas ortogonalmente sobre una máscara booleana."""
    filas = [int(y) for y in np.where(mascara.sum(axis=1) >= max(4, min_w // 3))[0]]
    cajas: list[tuple[int, int, int, int]] = []
    for y1, y2 in agrupar_runs(filas, max_gap=gap_y):
        bh = y2 - y1 + 1
        if not (min_h <= bh <= max_h):
            continue
        sub = mascara[y1 : y2 + 1, :]
        cols = [int(x) for x in np.where(sub.sum(axis=0) >= max(3, bh // 4))[0]]
        for x1, x2 in agrupar_runs(cols, max_gap=gap_x):
            bw = x2 - x1 + 1
            if not (min_w <= bw <= max_w):
                continue
            rec = mascara[y1 : y2 + 1, x1 : x2 + 1]
            # Ajustar límites verticales reales dentro del intervalo X
            ys_reales = np.where(rec.sum(axis=1) >= max(3, bw // 5))[0]
            if len(ys_reales) == 0:
                continue
            ry1 = y1 + int(ys_reales[0])
            ry2 = y1 + int(ys_reales[-1])
            rh = ry2 - ry1 + 1
            if not (min_h <= rh <= max_h):
                continue
            densidad = float(mascara[ry1 : ry2 + 1, x1 : x2 + 1].mean())
            if densidad >= min_densidad:
                cajas.append((x1, ry1, bw, rh))
    return cajas


def detectar_grillas_casillas(imagen_rgb: Image.Image) -> tuple[GrillaCasillas, ...]:
    """Detecta matrices regulares de casillas cuadradas ☐ y distingue ejemplo impreso vs lápiz."""
    arr_rgb = np.array(imagen_rgb, dtype=np.int16)
    gris = np.array(imagen_rgb.convert("L"), dtype=np.int16)
    alto, ancho = gris.shape

    borde_gris = ((gris >= 100) & (gris <= 228)).astype(np.int32)
    ii_b = np.pad(borde_gris, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    ii_g = np.pad(gris.astype(np.int64), ((1, 0), (1, 0))).cumsum(0).cumsum(1)

    candidatos: list[tuple[float, int, int, int]] = []
    for s in (28, 31, 34):
        t = max(4, s // 5)
        ys = np.arange(int(alto * 0.12), int(alto * 0.92) - s, 2)
        xs = np.arange(int(ancho * 0.34), int(ancho * 0.94) - s, 2)
        if len(ys) == 0 or len(xs) == 0:
            continue
        yy, xx = np.meshgrid(ys, xs, indexing="ij")
        ext_b = _suma_rect(ii_b, xx, yy, xx + s, yy + s)
        int_b = _suma_rect(ii_b, xx + t, yy + t, xx + s - t, yy + s - t)
        area_anillo = s * s - (s - 2 * t) * (s - 2 * t)
        area_int = (s - 2 * t) * (s - 2 * t)
        ratio_anillo = (ext_b - int_b) / area_anillo

        top_b = _suma_rect(ii_b, xx + 2, yy, xx + s - 2, yy + t) / ((s - 4) * t)
        bot_b = _suma_rect(ii_b, xx + 2, yy + s - t, xx + s - 2, yy + s) / ((s - 4) * t)
        lef_b = _suma_rect(ii_b, xx, yy + 2, xx + t, yy + s - 2) / (t * (s - 4))
        rig_b = _suma_rect(ii_b, xx + s - t, yy + 2, xx + s, yy + s - 2) / (t * (s - 4))

        pad = 6
        halo_g = (
            _suma_rect(ii_g, xx - pad, yy - pad, xx + s + pad, yy + s + pad)
            - _suma_rect(ii_g, xx, yy, xx + s, yy + s)
        ) / ((s + 2 * pad) ** 2 - s * s)
        int_g = _suma_rect(ii_g, xx + t, yy + t, xx + s - t, yy + s - t) / area_int

        masc = (
            (ratio_anillo > 0.38)
            & (top_b > 0.30)
            & (bot_b > 0.30)
            & (lef_b > 0.30)
            & (rig_b > 0.30)
            & (halo_g > 228)
            & (int_g > 214)
            & ((int_b / area_int) < 0.22)
        )
        my, mx = np.where(masc)
        for iy, ix in zip(my, mx):
            x0, y0 = int(xs[ix]), int(ys[iy])
            sub_int = gris[y0 + 5 : y0 + s - 5, x0 + 5 : x0 + s - 5]
            if sub_int.size > 0 and int(np.percentile(sub_int, 5)) >= 202:
                candidatos.append((float(ratio_anillo[iy, ix]), x0, y0, s))

    candidatos.sort(reverse=True)
    unicos: list[tuple[int, int, int]] = []
    for _, x0, y0, s in candidatos:
        if all(abs(x0 - ux) > 20 or abs(y0 - uy) > 20 for ux, uy, _ in unicos):
            unicos.append((x0, y0, s))

    # Agrupar en columnas X y partir cualquier columna si hay un salto vertical > 140px
    columnas_x_raw: list[list[tuple[int, int, int]]] = []
    for x0, y0, s in sorted(unicos, key=lambda c: c[0]):
        colocado = False
        for col in columnas_x_raw:
            if abs(x0 - median([c[0] for c in col])) <= 18:
                col.append((x0, y0, s))
                colocado = True
                break
        if not colocado:
            columnas_x_raw.append([(x0, y0, s)])

    tramos_columna: list[list[tuple[int, int, int]]] = []
    for col in columnas_x_raw:
        col_ord = sorted(col, key=lambda p: p[1])
        tramo = [col_ord[0]]
        for p in col_ord[1:]:
            if (p[1] - tramo[-1][1]) <= 140:
                tramo.append(p)
            else:
                if len(tramo) >= 4:
                    tramos_columna.append(tramo)
                tramo = [p]
        if len(tramo) >= 4:
            tramos_columna.append(tramo)

    if len(tramos_columna) < 2:
        return ()

    # Elegir la banda vertical dominante y quedarse solo con las columnas que solapan >= 55% en Y
    ancla_col = max(tramos_columna, key=len)
    ay1, ay2 = ancla_col[0][1] - 35, ancla_col[-1][1] + 35
    cols_validas = [
        c
        for c in tramos_columna
        if (min(ay2, c[-1][1] + 35) - max(ay1, c[0][1] - 35)) >= 0.55 * max(1, (c[-1][1] - c[0][1] + 70))
    ]
    if len(cols_validas) < 2:
        return ()

    cols_validas.sort(key=lambda c: median([p[0] for p in c]))
    xs_col = [int(round(median([p[0] for p in c]))) for c in cols_validas]
    tam_med = int(round(median([p[2] for c in cols_validas for p in c])))

    # Estimar inclinación leve de página (dy/dx) emparejando casillas de igual fila entre columnas
    pendientes: list[float] = []
    for i in range(len(cols_validas) - 1):
        dx = xs_col[i + 1] - xs_col[i]
        if dx <= 20:
            continue
        for _, y_a, _ in cols_validas[i]:
            cercanos = [y_b for _, y_b, _ in cols_validas[i + 1] if abs(y_b - y_a) <= 18]
            if len(cercanos) == 1:
                pendientes.append((cercanos[0] - y_a) / dx)
    pendiente = float(median(pendientes)) if pendientes else 0.0

    # Proyectar todas las Y al eje X de la primera columna para obtener las M filas completas
    x_ref = xs_col[0]
    ys_proy: list[float] = []
    for col_idx, col in enumerate(cols_validas):
        for x_p, y_p, _ in col:
            ys_proy.append(y_p - pendiente * (x_p - x_ref))
    ys_proy.sort()

    filas_ref: list[list[float]] = []
    for yp in ys_proy:
        if not filas_ref or abs(yp - median(filas_ref[-1])) > 22:
            filas_ref.append([yp])
        else:
            filas_ref[-1].append(yp)

    ys_base = [int(round(median(f))) for f in filas_ref]
    if len(ys_base) < 4:
        return ()

    sat = arr_rgb.max(axis=2) - arr_rgb.min(axis=2)
    filas_casillas: list[tuple[CasillaDetectada, ...]] = []
    for idx_fila, y_b in enumerate(ys_base):
        celdas_fila: list[CasillaDetectada] = []
        for x_c in xs_col:
            y_c = int(round(y_b + pendiente * (x_c - x_ref)))
            sub_g = gris[max(0, y_c + 2) : min(alto, y_c + tam_med - 2), max(0, x_c + 2) : min(ancho, x_c + tam_med - 2)]
            sub_s = sat[max(0, y_c + 2) : min(alto, y_c + tam_med - 2), max(0, x_c + 2) : min(ancho, x_c + tam_med - 2)]
            # ADR-02: Solo marcar ☒ si es la fila 1 de ejemplo impreso con tinta negra neutra real (<100 y baja saturación)
            pix_tinta_impresa = int(((sub_g < 100) & (sub_s <= 25)).sum())
            marcada = idx_fila == 0 and pix_tinta_impresa >= 22
            celdas_fila.append(CasillaDetectada(x=x_c, y=y_c, tamano=tam_med, marcada_impresa=marcada))
        filas_casillas.append(tuple(celdas_fila))

    return (
        GrillaCasillas(
            columnas_x=tuple(xs_col),
            filas_y=tuple(ys_base),
            casillas=tuple(filas_casillas),
        ),
    )


def ejecutar_pasada2_lote(
    imagenes_enderezadas: dict[int, Image.Image],
    orden_hojas: list[int],
    tmp: Path,
) -> tuple[dict[int, tuple[ZonaVisual, ...]], dict[int, tuple[GrillaCasillas, ...]], dict[int, Image.Image]]:
    """Detecta insignias, cintas, píldoras, cajas y grillas ☐, y enmascara píldoras naranjas."""
    zonas_crudas: dict[int, list[ZonaVisual]] = {h: [] for h in orden_hojas}
    grillas_por_hoja: dict[int, tuple[GrillaCasillas, ...]] = {}
    imagenes_sin_pildoras: dict[int, Image.Image] = {}

    tareas_ocr: list[tuple[int, int, str, Path]] = []
    rutas_ocr: list[Path] = []

    for hoja_pdf in orden_hojas:
        im = imagenes_enderezadas[hoja_pdf]
        arr = np.array(im, dtype=np.int16)
        alto, ancho, _ = arr.shape
        r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]

        # 1. Insignias azules cuadradas de sección (margen izquierdo)
        masc_azul = np.zeros((alto, ancho), dtype=bool)
        lim_x_azul = int(ancho * 0.30)
        masc_azul[: int(alto * 0.90), :lim_x_azul] = (
            (b[: int(alto * 0.90), :lim_x_azul] - r[: int(alto * 0.90), :lim_x_azul] > 45)
            & (b[: int(alto * 0.90), :lim_x_azul] > 135)
            & (g[: int(alto * 0.90), :lim_x_azul] > 105)
        )
        for bx, by, bw, bh in _extraer_cajas_mascara(masc_azul, 44, 112, 44, 112, min_densidad=0.48):
            if 0.72 <= (bw / bh) <= 1.38:
                idx_z = len(zonas_crudas[hoja_pdf])
                zonas_crudas[hoja_pdf].append(ZonaVisual("insignia_seccion", bx, by, bw, bh))
                # Aislar dígito blanco neutro (B - R < 42) evitando el brillo celeste superior del ícono
                y_i1, y_i2 = by + int(bh * 0.17), by + int(bh * 0.89)
                x_i1, x_i2 = bx + int(bw * 0.16), bx + int(bw * 0.84)
                sub_r = arr[y_i1:y_i2, x_i1:x_i2, 0]
                sub_b = arr[y_i1:y_i2, x_i1:x_i2, 2]
                bin_dig = np.where((sub_r > 160) & ((sub_b - sub_r) < 42), 0, 255).astype(np.uint8)
                ys_d, xs_d = np.where(bin_dig == 0)
                if len(xs_d) >= 5:
                    rec_d = bin_dig[
                        max(0, int(ys_d.min()) - 3) : min(bin_dig.shape[0], int(ys_d.max()) + 4),
                        max(0, int(xs_d.min()) - 4) : min(bin_dig.shape[1], int(xs_d.max()) + 5),
                    ]
                    lienzo = crear_lienzo_anclado(Image.fromarray(rec_d, mode="L"), ancla="Page", alto_objetivo=45.0)
                    rp = (tmp / f"p2_sec_h{hoja_pdf:03d}_{idx_z}.png").resolve()
                    lienzo.save(rp)
                    rutas_ocr.append(rp)
                    tareas_ocr.append((hoja_pdf, idx_z, "seccion", rp))

        # 2. Píldoras naranjas (PAIR WORK / GROUP WORK / CLASS ACTIVITY)
        masc_nar = (r > 185) & (g > 90) & (g < 200) & ((r - b) > 75)
        cajas_pildora = _extraer_cajas_mascara(masc_nar, 85, 310, 18, 52, min_densidad=0.48)
        for ox, oy, ow, oh in cajas_pildora:
            idx_z = len(zonas_crudas[hoja_pdf])
            zonas_crudas[hoja_pdf].append(ZonaVisual("pildora_actividad", ox, oy, ow, oh))
            sub_b = 255 - arr[max(0, oy - 2) : min(alto, oy + oh + 2), max(0, ox - 2) : min(ancho, ox + ow + 2), 2].clip(0, 255).astype(np.uint8)
            rp = (tmp / f"p2_pil_h{hoja_pdf:03d}_{idx_z}.png").resolve()
            Image.fromarray(sub_b, mode="L").resize((ow * 2, oh * 2), Image.Resampling.BICUBIC).convert("RGB").save(rp)
            rutas_ocr.append(rp)
            tareas_ocr.append((hoja_pdf, idx_z, "pildora", rp))

        # 3. Cintas moradas anchas (Preview / Follow-up / Watch the video)
        masc_mor = (b - g > 20) & (r > 60) & (b > 95) & (g < 145)
        for mx, my, mw, mh in _extraer_cajas_mascara(masc_mor, int(ancho * 0.42), ancho, 28, 90, min_densidad=0.35, gap_x=20):
            zonas_crudas[hoja_pdf].append(ZonaVisual("cinta_morada", mx, my, mw, mh))

        # 4. Barras de encabezado de tabla (verdes o azules anchas)
        masc_verde = (g - r > 22) & (g > 95) & (b < g + 25)
        for gx, gy, gw_b, gh_b in _extraer_cajas_mascara(masc_verde, int(ancho * 0.42), ancho, 24, 75, min_densidad=0.40, gap_x=20):
            zonas_crudas[hoja_pdf].append(ZonaVisual("barra_tabla_verde", gx, gy, gw_b, gh_b))

        masc_cian = (b - r > 55) & (b > 160)
        for cx, cy, cw_b, ch_b in _extraer_cajas_mascara(masc_cian, int(ancho * 0.40), ancho, 24, 80, min_densidad=0.35, gap_x=25):
            zonas_crudas[hoja_pdf].append(ZonaVisual("barra_tabla_azul", cx, cy, cw_b, ch_b))

        # 5. Caja enmarcada lila de banco de vocabulario (ej. pág. 10)
        masc_lila = (r > 155) & (b > 155) & (r - g > 16) & (b - g > 16)
        filas_lila = [int(y) for y in np.where(masc_lila.sum(axis=1) > ancho * 0.38)[0]]
        runs_lila = agrupar_runs(filas_lila, max_gap=6)
        if len(runs_lila) >= 2:
            for idx_r in range(len(runs_lila) - 1):
                y_sup = runs_lila[idx_r][0]
                y_inf = runs_lila[idx_r + 1][1]
                if 80 <= (y_inf - y_sup) <= 280:
                    xs_lila = np.where(masc_lila[y_sup : y_inf + 1, :].sum(axis=0) > 6)[0]
                    if len(xs_lila) >= 2 and (xs_lila[-1] - xs_lila[0]) > ancho * 0.45:
                        zonas_crudas[hoja_pdf].append(
                            ZonaVisual("caja_vocabulario", int(xs_lila[0]), y_sup, int(xs_lila[-1] - xs_lila[0]), y_inf - y_sup)
                        )

        # 6. Grillas regulares de casillas ☐
        grillas_por_hoja[hoja_pdf] = detectar_grillas_casillas(im)

        # 7. Enmascarar en blanco SOLO las cajas verificadas de píldora naranja (preservando texto naranja sobre blanco)
        arr_limpio = np.array(im, dtype=np.uint8, copy=True)
        for ox, oy, ow, oh in cajas_pildora:
            arr_limpio[max(0, oy - 4) : min(alto, oy + oh + 4), max(0, ox - 4) : min(ancho, ox + ow + 4)] = 255
        imagenes_sin_pildoras[hoja_pdf] = Image.fromarray(arr_limpio, mode="RGB")

    ocr_z = ejecutar_ocr_texto(rutas_ocr, tmp, "zonas")
    for hoja_pdf, idx_z, clase, rp in tareas_ocr:
        raw = ocr_z.get(rp, "")
        z = zonas_crudas[hoja_pdf][idx_z]
        etiqueta = ""
        if clase == "seccion":
            sin_ancla = re.sub(r"\b(?:page|item)\b[?:!.,]*", " ", raw, flags=re.IGNORECASE).strip()
            reparado = (
                sin_ancla.replace("I", "1")
                .replace("l", "1")
                .replace("O", "0")
                .replace("B", "8")
                .replace("S", "5")
            )
            m = re.findall(r"\d{1,2}", reparado)
            if m and 1 <= int(m[-1]) <= 20:
                etiqueta = m[-1]
        else:
            up = raw.upper()
            if "PAIR" in up:
                etiqueta = "Pair work"
            elif "GROUP" in up:
                etiqueta = "Group work"
            elif "CLASS" in up:
                etiqueta = "Class activity"
        zonas_crudas[hoja_pdf][idx_z] = ZonaVisual(z.tipo, z.x, z.y, z.ancho, z.alto, etiqueta=etiqueta)

    zonas_finales = {h: tuple(zs) for h, zs in zonas_crudas.items()}
    return zonas_finales, grillas_por_hoja, imagenes_sin_pildoras
