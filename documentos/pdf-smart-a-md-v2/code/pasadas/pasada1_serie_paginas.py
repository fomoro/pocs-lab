"""Pasada 1: Detección dual de número de página y reconciliación de serie con doble umbral."""

from dataclasses import dataclass
import math
from pathlib import Path
import re

import numpy as np
from PIL import Image, ImageOps

from pdf_smart_a_md_v2.winrt_ocr import crear_lienzo_anclado, ejecutar_ocr_texto

_FRASES_PIE_UNIDAD = (
    "Good memories",
    "Life in the city",
    "Making changes",
    "Have you ever tried it?",
    "Hit the road!",
    "Sure. No problem!",
    "What's this for?",
    "Let's celebrate!",
    "Back to the future",
    "I don't like working on weekends!",
    "It's really worth seeing!",
    "It's a long story.",
    "That's entertainment!",
    "Now I get it!",
    "I wouldn't have done that.",
    "Making excuses",
)


@dataclass(frozen=True)
class LecturaCrudaHoja:
    """Resultado individual de lectura de pie antes de reconciliar la serie del PDF."""

    hoja_pdf: int
    numero_crudo: int | None
    confianza: int
    metodo_crudo: str
    unidad_pie: str
    lado_detectado: str
    rotacion_aplicada: int
    pista_preliminar: bool = False


@dataclass(frozen=True)
class NumeracionReconciliada:
    """Resultado auditado de numeración tras aplicar las reglas de serie del lote."""

    hoja_pdf: int
    pagina_libro: int | None
    numero_ocr_crudo: int | None
    identificador_preliminar: str
    metodo_numero: str
    unidad_pie: str
    lado_detectado: str
    rotacion_aplicada: int


def agrupar_runs(indices: list[int], max_gap: int = 2) -> list[tuple[int, int]]:
    """Agrupa índices enteros cercanos en intervalos cerrados (inicio, fin)."""
    runs: list[list[int]] = []
    for idx in indices:
        if not runs or idx > runs[-1][1] + max_gap:
            runs.append([idx, idx])
        else:
            runs[-1][1] = idx
    return [(r[0], r[1]) for r in runs]


def extraer_unidad_pie(texto_ocr: str) -> str:
    """Extrae 'Unit X' o el título conocido de unidad si aparece en el pie."""
    m = re.search(r"\b(Units?\s*\d+(?:\s*[-–—]\s*\d+)?)\b", texto_ocr, flags=re.IGNORECASE)
    if m:
        return re.sub(r"\s+", " ", m.group(1)).strip().title()
    bajo = texto_ocr.lower()
    for frase in _FRASES_PIE_UNIDAD:
        if frase.lower() in bajo:
            return frase
    return ""


def normalizar_digitos_pastilla(texto_anclado: str) -> int | None:
    """Extrae el entero leído junto al ancla 'Page', reparando homógrafos típicos de pastilla."""
    if not texto_anclado:
        return None
    sin_ancla = re.sub(r"\bpage\b[?:!.,]*", " ", texto_anclado, flags=re.IGNORECASE).strip()
    if not sin_ancla:
        return None
    # Reparar homógrafos solo en tokens cortos de pastilla (ej. '3B' -> '38', 'IO' -> '10')
    tokens = []
    for tok in sin_ancla.split():
        limpio = re.sub(r"[^A-Za-z0-9]", "", tok)
        if not limpio or len(limpio) > 3:
            continue
        reparado = (
            limpio.replace("B", "8")
            .replace("O", "0")
            .replace("o", "0")
            .replace("I", "1")
            .replace("l", "1")
            .replace("S", "5")
        )
        if reparado.isdigit():
            val = int(reparado)
            if 1 <= val <= 400:
                tokens.append(val)
    return tokens[-1] if tokens else None


def extraer_numero_tira(texto_ocr: str, lado: str) -> tuple[int | None, int]:
    """Extrae número y confianza desde la tira inferior invertida."""
    if not texto_ocr:
        return None, 0
    limpio = re.sub(r"\bUnits?\s*\d+(?:\s*[-–—]\s*\d+)?", " ", texto_ocr, flags=re.IGNORECASE)
    limpio = re.sub(r"\b(?:CD|VRB|T)\s*[-:]?\s*\d+(?:/\d+)?", " ", limpio, flags=re.IGNORECASE)
    limpio = re.sub(r"\b(?:Friend|Student|Speaker|Part)\s+\d+\s*:", " ", limpio, flags=re.IGNORECASE)
    cands = [int(m.group(0)) for m in re.finditer(r"\b(\d{1,3})\b", limpio) if 1 <= int(m.group(0)) <= 400]
    if not cands:
        return None, 0
    numero = cands[0] if lado == "izquierda" else cands[-1]
    puntaje = 60 + (25 if extraer_unidad_pie(texto_ocr) else 0)
    if re.fullmatch(r"\d{1,3}", limpio.strip()):
        puntaje += 15
    return numero, puntaje


def aislar_pastilla_anclada(esquina_rgb: Image.Image, lado: str) -> Image.Image | None:
    """Aísla los dígitos blancos de la pastilla negra sin mezclar 'Unit X' y añade ancla 'Page'."""
    arr = np.array(esquina_rgb.convert("L"))
    gh, gw = arr.shape
    xs_val = slice(40, gw) if lado == "izquierda" else slice(0, max(1, gw - 40))
    filas_osc = [int(y) for y in np.where((arr[:, xs_val] < 130).sum(axis=1) > max(8, (gw - 40) * 0.10))[0]]
    y_runs = [r for r in agrupar_runs(filas_osc, max_gap=2) if 12 <= (r[1] - r[0] + 1) <= 56]

    mejor: tuple[int, np.ndarray] | None = None
    for y1, y2 in y_runs:
        if y2 >= gh - 3:
            continue
        bh = y2 - y1 + 1
        banda = arr[y1 : y2 + 1, :]
        col_osc = (banda < 130).sum(axis=0)
        col_blanca = (banda > 200).mean(axis=0) > 0.82

        # Cortar en brechas blancas >= 7px para separar la pastilla del texto 'Unit X'
        segmentos: list[tuple[int, int]] = []
        actual: list[int] = []
        racha_blanca = 0
        for x in range(gw):
            if col_blanca[x]:
                racha_blanca += 1
                if racha_blanca >= 7 and actual:
                    segmentos.append((actual[0], actual[-1]))
                    actual = []
            else:
                racha_blanca = 0
                if col_osc[x] >= max(3, int(bh * 0.18)):
                    actual.append(x)
        if actual:
            segmentos.append((actual[0], actual[-1]))

        for xr1, xr2 in segmentos:
            pw = xr2 - xr1 + 1
            if pw < 32 or pw > gw * 0.78 or (banda[:, xr1 : xr2 + 1] < 135).mean() < 0.45:
                continue
            s1 = max(xr1 + 4, xr2 - 80, 36) if lado == "izquierda" else xr1 + 2
            s2 = xr2 - 2 if lado == "izquierda" else min(xr2 - 4, xr1 + 80, gw - 36)
            if s2 <= s1 + 6:
                continue
            nucleo = banda[2 : max(3, bh - 2), s1 : s2 + 1]
            cols_claras = np.where((nucleo > 155).sum(axis=0) >= 2)[0]
            if len(cols_claras) < 4:
                continue
            bx1 = max(0, int(cols_claras[0]) - 6)
            bx2 = min(nucleo.shape[1], int(cols_claras[-1]) + 7)
            recorte = nucleo[:, bx1:bx2]
            if mejor is None or pw > mejor[0]:
                mejor = (pw, recorte)

    if mejor is None:
        return None
    inv = 255 - mejor[1]
    lo, hi = float(np.percentile(inv, 5)), float(np.percentile(inv, 95))
    norm = np.clip((inv - lo) * 255.0 / max(1.0, hi - lo), 0, 255).astype(np.uint8)
    return crear_lienzo_anclado(Image.fromarray(norm, mode="L"), ancla="Page")


def _buscar_segmentos_paso(
    lecturas: list[LecturaCrudaHoja], paso: int
) -> list[tuple[int, int, int, int]]:
    """Halla tramos contiguos (idx_ini, idx_fin, intercepto_a, inliers) con >= 4 aciertos exactos."""
    offsets = [
        (idx, lec.numero_crudo - paso * lec.hoja_pdf)
        for idx, lec in enumerate(lecturas)
        if lec.numero_crudo is not None
    ]
    if len(offsets) < 4:
        return []

    # Probar cada intercepto 'a' con soporte >= 4 y delimitar su rango contiguo sin chocar con otro tramo >= 4
    conteo_a: dict[int, list[int]] = {}
    for idx, a_val in offsets:
        conteo_a.setdefault(a_val, []).append(idx)

    candidatos_a = sorted(
        ((a_val, idxs) for a_val, idxs in conteo_a.items() if len(idxs) >= 4),
        key=lambda par: par[1][0],
    )
    if not candidatos_a:
        return []

    tramos: list[tuple[int, int, int, int]] = []
    for pos, (a_val, idxs) in enumerate(candidatos_a):
        ini = 0 if pos == 0 else candidatos_a[pos - 1][1][-1] + 1
        fin = (len(lecturas) - 1) if pos + 1 == len(candidatos_a) else candidatos_a[pos + 1][1][0] - 1
        inliers = sum(1 for i in idxs if ini <= i <= fin)
        if inliers >= 4 and ini <= fin:
            tramos.append((ini, fin, a_val, inliers))
    return tramos


def reconciliar_serie_pdf(lecturas: list[LecturaCrudaHoja]) -> list[NumeracionReconciliada]:
    """Aplica el doble umbral sobre total N y leídas L antes de inferir o corregir páginas."""
    total_n = len(lecturas)
    if total_n == 0:
        return []

    leidas_l = sum(1 for lec in lecturas if lec.numero_crudo is not None)
    min_inliers = max(4, math.ceil(0.50 * total_n))

    mejor_paso: tuple[int, list[tuple[int, int, int, int]]] | None = None
    for paso in (-2, -1, 1, 2):
        tramos = _buscar_segmentos_paso(lecturas, paso)
        inliers_tot = sum(t[3] for t in tramos)
        if leidas_l > 0 and inliers_tot >= min_inliers and (inliers_tot / leidas_l) >= 0.75:
            if mejor_paso is None or inliers_tot > sum(t[3] for t in mejor_paso[1]):
                mejor_paso = (paso, tramos)

    if mejor_paso is not None:
        paso_elegido, tramos_elegidos = mejor_paso
        mapa_tramo: dict[int, int] = {}
        for ini, fin, a_val, _ in tramos_elegidos:
            for idx in range(ini, fin + 1):
                esperado = a_val + paso_elegido * lecturas[idx].hoja_pdf
                if 1 <= esperado <= 400:
                    mapa_tramo[idx] = esperado

        salida: list[NumeracionReconciliada] = []
        for idx, lec in enumerate(lecturas):
            esperado = mapa_tramo.get(idx)
            if esperado is None:
                metodo = lec.metodo_crudo if lec.numero_crudo is not None else "sin_lectura"
                num_final = lec.numero_crudo
            elif lec.numero_crudo is None:
                num_final = esperado
                metodo = "serie_inferida"
            elif lec.numero_crudo != esperado:
                num_final = esperado
                metodo = "serie_corregida"
            else:
                num_final = lec.numero_crudo
                metodo = lec.metodo_crudo
            salida.append(
                NumeracionReconciliada(
                    hoja_pdf=lec.hoja_pdf,
                    pagina_libro=num_final,
                    numero_ocr_crudo=lec.numero_crudo,
                    identificador_preliminar="",
                    metodo_numero=metodo,
                    unidad_pie=lec.unidad_pie,
                    lado_detectado=lec.lado_detectado,
                    rotacion_aplicada=lec.rotacion_aplicada,
                )
            )
        return salida

    # Sin consenso de serie: evaluar si el PDF completo es preliminar sin serie arábiga
    pistas_prelim = sum(1 for lec in lecturas if lec.pista_preliminar)
    if total_n >= 4 and leidas_l < 2 and pistas_prelim >= 1:
        return [
            NumeracionReconciliada(
                hoja_pdf=lec.hoja_pdf,
                pagina_libro=None,
                numero_ocr_crudo=lec.numero_crudo,
                identificador_preliminar=f"pre_{lec.hoja_pdf:02d}",
                metodo_numero="preliminar",
                unidad_pie=lec.unidad_pie,
                lado_detectado=lec.lado_detectado,
                rotacion_aplicada=lec.rotacion_aplicada,
            )
            for lec in lecturas
        ]

    # Caso corto (N < 4) o dudoso sin consenso (N >= 4): jamás inventar ni sobrescribir
    resultado_conservador: list[NumeracionReconciliada] = []
    for lec in lecturas:
        if lec.numero_crudo is None:
            metodo = "sin_lectura"
        elif total_n >= 4:
            metodo = "dudoso_sin_consenso"
        else:
            metodo = lec.metodo_crudo
        resultado_conservador.append(
            NumeracionReconciliada(
                hoja_pdf=lec.hoja_pdf,
                pagina_libro=lec.numero_crudo,
                numero_ocr_crudo=lec.numero_crudo,
                identificador_preliminar="",
                metodo_numero=metodo,
                unidad_pie=lec.unidad_pie,
                lado_detectado=lec.lado_detectado,
                rotacion_aplicada=lec.rotacion_aplicada,
            )
        )
    return resultado_conservador


def ejecutar_pasada1_lote(
    imagenes_crudas: dict[int, Image.Image],
    orden_hojas: list[int],
    lado_esperado: str,
    enderezar_hojas: bool,
    tmp: Path,
) -> tuple[list[NumeracionReconciliada], dict[int, Image.Image]]:
    """Ejecuta la lectura dual (pastilla + tira) y reconcilia la serie completa del PDF."""
    lados = ("izquierda", "derecha") if lado_esperado == "auto" else (lado_esperado,)
    rutas_tira: list[Path] = []
    rutas_pastilla: list[Path] = []
    cands_hoja: dict[int, list[tuple[int, str, Path, Path | None]]] = {}

    for hoja_pdf in orden_hojas:
        im = imagenes_crudas[hoja_pdf]
        rots = (90, 270) if (enderezar_hojas and im.width > im.height) else (0,)
        cands_hoja[hoja_pdf] = []
        for rot in rots:
            im_r = im.rotate(rot, expand=True) if rot else im
            w, h = im_r.size
            for lado in lados:
                x1 = 0 if lado == "izquierda" else int(w * 0.62)
                x2 = int(w * 0.38) if lado == "izquierda" else w
                # Tira normal para detectar 'Unit X' + invertida para dígitos blancos
                tira_norm = im_r.crop((x1, int(h * 0.925), x2, h))
                tira_inv = ImageOps.invert(im_r.crop((x1, int(h * 0.935), x2, h)))
                combo_tira = Image.new("RGB", (tira_norm.width, tira_norm.height + tira_inv.height + 12), (255, 255, 255))
                combo_tira.paste(tira_norm, (0, 0))
                combo_tira.paste(tira_inv, (0, tira_norm.height + 12))
                r_tira = (tmp / f"p1_tira_h{hoja_pdf:03d}_r{rot}_{lado}.png").resolve()
                combo_tira.save(r_tira)
                rutas_tira.append(r_tira)

                esquina_pill = im_r.crop((x1, int(h * 0.90), x2, h))
                pill_img = aislar_pastilla_anclada(esquina_pill, lado=lado)
                r_pill: Path | None = None
                if pill_img is not None:
                    r_pill = (tmp / f"p1_pill_h{hoja_pdf:03d}_r{rot}_{lado}.png").resolve()
                    pill_img.save(r_pill)
                    rutas_pastilla.append(r_pill)

                cands_hoja[hoja_pdf].append((rot, lado, r_tira, r_pill))

    ocr_tira = ejecutar_ocr_texto(rutas_tira, tmp, "tira")
    ocr_pill = ejecutar_ocr_texto(rutas_pastilla, tmp, "pill")

    lecturas_crudas: list[LecturaCrudaHoja] = []
    for hoja_pdf in orden_hojas:
        mejor_num: int | None = None
        mejor_sc = 0
        mejor_metodo = "sin_lectura"
        mejor_rot = cands_hoja[hoja_pdf][0][0]
        mejor_lado = "indeterminado"
        mejor_uni = ""
        es_prelim = False

        for rot, lado, r_tira, r_pill in cands_hoja[hoja_pdf]:
            txt_tira = ocr_tira.get(r_tira, "")
            uni = extraer_unidad_pie(txt_tira)
            if re.search(r"\b(?:classroom\s+language|[ivx]{2,4})\b", txt_tira, flags=re.IGNORECASE):
                es_prelim = True

            if r_pill is not None:
                num_pill = normalizar_digitos_pastilla(ocr_pill.get(r_pill, ""))
                if num_pill is not None:
                    sc_pill = 95 + (10 if uni else 0)
                    if sc_pill > mejor_sc:
                        mejor_num, mejor_sc = num_pill, sc_pill
                        mejor_metodo, mejor_rot, mejor_lado = "pastilla_aislada", rot, lado
                        if uni:
                            mejor_uni = uni

            num_tira, sc_tira = extraer_numero_tira(txt_tira, lado)
            if num_tira is not None and sc_tira > mejor_sc:
                mejor_num, mejor_sc = num_tira, sc_tira
                mejor_metodo, mejor_rot, mejor_lado = "tira_invertida", rot, lado
                if uni:
                    mejor_uni = uni
            elif mejor_num is None and uni and not mejor_uni:
                mejor_uni, mejor_rot, mejor_lado = uni, rot, lado

        lecturas_crudas.append(
            LecturaCrudaHoja(
                hoja_pdf=hoja_pdf,
                numero_crudo=mejor_num,
                confianza=mejor_sc,
                metodo_crudo=mejor_metodo,
                unidad_pie=mejor_uni,
                lado_detectado=mejor_lado,
                rotacion_aplicada=mejor_rot,
                pista_preliminar=es_prelim,
            )
        )

    reconciliadas = reconciliar_serie_pdf(lecturas_crudas)
    enderezadas: dict[int, Image.Image] = {}
    for rec in reconciliadas:
        base = imagenes_crudas[rec.hoja_pdf]
        enderezadas[rec.hoja_pdf] = base.rotate(rec.rotacion_aplicada, expand=True) if rec.rotacion_aplicada else base
    return reconciliadas, enderezadas
