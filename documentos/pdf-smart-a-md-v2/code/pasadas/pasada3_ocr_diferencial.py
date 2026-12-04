"""Pasada 3: OCR diferencial nítido (1.5x Lanczos sin blanqueo destructivo + filtro anti-lápiz)."""

from pathlib import Path
import re

import numpy as np
from PIL import Image, ImageEnhance

from pdf_smart_a_md_v2.contratos import LineaOcr
from pdf_smart_a_md_v2.winrt_ocr import ejecutar_ocr_cajas

_ESCALA_NITIDEZ = 1.5

_REEMPLAZOS_OCR_IMPRESO = (
    (re.compile(r"\bWA\s*(?:rcH|TCH)\s+FOR\s+DETAILS\b", re.IGNORECASE), "WATCH FOR DETAILS"),
    (re.compile(r"\bROLE\s+PLA\s*Y\b", re.IGNORECASE), "ROLE PLAY"),
    (re.compile(r"\bborn\.\s*jn\b"), "born in"),
    (re.compile(r"\bdoes\s+It\s+have\?"), "does it have?"),
    (re.compile(r"^2,\s+How\b"), "2. How"),
    (re.compile(r'(["“])l\s+like\b'), r"\1I like"),
    (re.compile(r"^=\s*Preview\b", re.IGNORECASE), "Preview"),
    (re.compile(r"^[E=]\s*Follow-up\b", re.IGNORECASE), "Follow-up"),
    (re.compile(r"^(?:v/|Y/)\s*(?=[a-z])"), "✓ "),
    (re.compile(r"\bCheck\s*\(?[vV✓/]+\)?\s*"), "Check "),
)


def preparar_imagen_exposicion_nitida(imagen_rgb: Image.Image) -> Image.Image:
    """Elimina solo trasluz extremo (>224 neutro) y escala 1.5x Lanczos sin erosionar grises impresos."""
    arr = np.array(imagen_rgb, dtype=np.uint8, copy=True)
    mx = arr.max(axis=2)
    mn = arr.min(axis=2)
    # Solo limpiar ruido muy pálido del reverso de hoja (jamás mn > 180 para proteger ejemplos grises)
    arr[(mn > 224) & ((mx - mn) < 14)] = 255
    limpia = Image.fromarray(arr, mode="RGB")
    reescalada = limpia.resize(
        (int(round(limpia.width * _ESCALA_NITIDEZ)), int(round(limpia.height * _ESCALA_NITIDEZ))),
        Image.Resampling.LANCZOS,
    )
    return ImageEnhance.Contrast(reescalada).enhance(1.12)


def _es_trazo_manuscrito_tenue(linea: LineaOcr, gris_pagina: np.ndarray) -> bool:
    """Descarta líneas aisladas cuya tinta carece de nitidez impresa (grafito suave en márgenes/rayas)."""
    txt = linea.texto.strip()
    if not txt:
        return True
    alto, ancho = gris_pagina.shape
    x1 = max(0, int(linea.x))
    y1 = max(0, int(linea.y))
    x2 = min(ancho, int(linea.x + linea.ancho) + 1)
    y2 = min(alto, int(linea.y + linea.alto) + 1)
    if x2 <= x1 + 2 or y2 <= y1 + 2:
        return True

    sub = gris_pagina[y1:y2, x1:x2]
    p2 = float(np.percentile(sub, 2))
    # Los ejemplos grises impresos de fábrica tienen bordes uniformes con p2 ~ 105..148;
    # el grafito muy pálido o fantasma de reverso queda con p2 > 168.
    if p2 > 168:
        return True
    return False


def normalizar_linea_ocr(texto: str) -> str:
    """Repara artefactos puntuales de líneas punteadas e íconos sin alterar vocabulario."""
    limpio = texto.strip()
    for patron, reemplazo in _REEMPLAZOS_OCR_IMPRESO:
        limpio = patron.sub(reemplazo, limpio)
    return limpio.strip()


def ejecutar_pasada3_lote(
    imagenes_sin_pildoras: dict[int, Image.Image],
    orden_hojas: list[int],
    tmp: Path,
) -> dict[int, tuple[LineaOcr, ...]]:
    """Ejecuta OCR espacial 1.5x y filtra trazos manuscritos tenues en coordenadas originales."""
    rutas_ocr: list[Path] = []
    mapa_rutas: dict[int, Path] = {}
    grises_base: dict[int, np.ndarray] = {}

    for hoja_pdf in orden_hojas:
        im_base = imagenes_sin_pildoras[hoja_pdf]
        grises_base[hoja_pdf] = np.array(im_base.convert("L"))
        im_nitida = preparar_imagen_exposicion_nitida(im_base)
        rp = (tmp / f"p3_sharp_h{hoja_pdf:03d}.png").resolve()
        im_nitida.save(rp)
        rutas_ocr.append(rp)
        mapa_rutas[hoja_pdf] = rp

    ocr_bruto = ejecutar_ocr_cajas(rutas_ocr, tmp, escala_inversa=1.0 / _ESCALA_NITIDEZ)

    salida: dict[int, tuple[LineaOcr, ...]] = {}
    for hoja_pdf in orden_hojas:
        gris = grises_base[hoja_pdf]
        lineas_depuradas: list[LineaOcr] = []
        for lin in ocr_bruto.get(mapa_rutas[hoja_pdf], ()):
            if _es_trazo_manuscrito_tenue(lin, gris):
                continue
            txt = normalizar_linea_ocr(lin.texto)
            if txt:
                lineas_depuradas.append(
                    LineaOcr(texto=txt, x=lin.x, y=lin.y, ancho=lin.ancho, alto=lin.alto)
                )
        salida[hoja_pdf] = tuple(lineas_depuradas)
    return salida
