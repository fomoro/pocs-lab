"""Motor OCR espacial y detector de número de página para libros Smart en Windows."""

import json
import re
import subprocess
import tempfile
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from pdf_smart_a_md.contratos import (
    LADOS_VALIDOS,
    MODOS_PROGRESO,
    LineaOcr,
    OpcionesSmartMd,
    ResultadoOcrHoja,
)

_SCRIPT_OCR_JSON_PS = r"""
Add-Type -AssemblyName System.Runtime.WindowsRuntime
[void][Windows.Globalization.Language, Windows.Globalization, ContentType=WindowsRuntime]
[void][Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime]
[void][Windows.Graphics.Imaging.BitmapDecoder, Windows.Foundation, ContentType=WindowsRuntime]

$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
})[0]

function Await($WinRtTask, $ResultType) {
    $netTask = $asTaskGeneric.MakeGenericMethod($ResultType).Invoke($null, @($WinRtTask))
    $netTask.Wait(-1) | Out-Null
    $netTask.Result
}

$lang = New-Object Windows.Globalization.Language('en-US')
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($lang)
if ($null -eq $engine) {
    $engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
}

$manifest = $args[0]
$mode = $args[1]
$paths = Get-Content -Path $manifest -Encoding UTF8

foreach ($path in $paths) {
    if ([string]::IsNullOrWhiteSpace($path)) { continue }
    $fs = [System.IO.File]::OpenRead($path)
    $stream = [System.IO.WindowsRuntimeStreamExtensions]::AsRandomAccessStream($fs)
    $decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $res = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])

    if ($mode -eq 'boxes') {
        $linesArr = @()
        foreach ($line in $res.Lines) {
            if ($line.Words.Count -eq 0) { continue }
            $minX = [double]::MaxValue
            $minY = [double]::MaxValue
            $maxX = 0.0
            $maxY = 0.0
            foreach ($w in $line.Words) {
                $r = $w.BoundingRect
                if ($r.X -lt $minX) { $minX = $r.X }
                if ($r.Y -lt $minY) { $minY = $r.Y }
                if (($r.X + $r.Width) -gt $maxX) { $maxX = $r.X + $r.Width }
                if (($r.Y + $r.Height) -gt $maxY) { $maxY = $r.Y + $r.Height }
            }
            $linesArr += @{
                t = [string]$line.Text
                x = [math]::Round($minX, 1)
                y = [math]::Round($minY, 1)
                w = [math]::Round(($maxX - $minX), 1)
                h = [math]::Round(($maxY - $minY), 1)
            }
        }
        $payload = @{ p = [string]$path; lines = $linesArr } | ConvertTo-Json -Compress -Depth 4
        Write-Output $payload
    } else {
        Write-Output ($path + "`t" + ($res.Text -replace "[\r\n]+", " "))
    }

    $stream.Dispose()
    $fs.Dispose()
}
"""


def limpiar_grafito_y_trasluz(imagen_rgb: Image.Image) -> Image.Image:
    """Blanquea trazos tenues de lápiz y trasluz del papel sin alterar colores impresos."""
    arr = np.array(imagen_rgb, dtype=np.uint8, copy=True)
    mx = arr.max(axis=2)
    mn = arr.min(axis=2)
    # Grafito gris claro y trasluz: luminancia alta y saturación muy baja
    mascara = (mn > 180) & ((mx - mn) < 18)
    arr[mascara] = 255
    return Image.fromarray(arr, mode="RGB")


def _ejecutar_ocr_texto(rutas: list[Path], tmp: Path, tag: str) -> dict[Path, str]:
    """Ejecuta OCR plano por lotes para recortes de esquinas y pastillas."""
    if not rutas:
        return {}
    script = tmp / "ocr_winrt.ps1"
    if not script.exists():
        script.write_text(_SCRIPT_OCR_JSON_PS, encoding="utf-8")

    manifest = tmp / f"manifest_txt_{tag}.txt"
    manifest.write_text("\n".join(str(p.resolve()) for p in rutas), encoding="utf-8")

    proc = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), str(manifest), "text"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if proc.returncode != 0 and not proc.stdout.strip():
        raise RuntimeError(f"Falló Windows OCR (texto): {proc.stderr.strip()}")

    salida: dict[Path, str] = {}
    for lin in proc.stdout.splitlines():
        if "\t" in lin:
            k, v = lin.split("\t", 1)
            salida[Path(k.strip()).resolve()] = v.strip()
    return salida


def _ejecutar_ocr_cajas(rutas: list[Path], tmp: Path) -> dict[Path, tuple[LineaOcr, ...]]:
    """Ejecuta OCR espacial devolviendo líneas con coordenadas por página."""
    if not rutas:
        return {}
    script = tmp / "ocr_winrt.ps1"
    if not script.exists():
        script.write_text(_SCRIPT_OCR_JSON_PS, encoding="utf-8")

    manifest = tmp / "manifest_boxes.txt"
    manifest.write_text("\n".join(str(p.resolve()) for p in rutas), encoding="utf-8")

    proc = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), str(manifest), "boxes"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if proc.returncode != 0 and not proc.stdout.strip():
        raise RuntimeError(f"Falló Windows OCR (cajas): {proc.stderr.strip()}")

    salida: dict[Path, tuple[LineaOcr, ...]] = {}
    for lin in proc.stdout.splitlines():
        lin = lin.strip()
        if not lin.startswith("{"):
            continue
        data = json.loads(lin)
        ruta = Path(data["p"]).resolve()
        raw_lines = data.get("lines") or []
        if isinstance(raw_lines, dict):
            raw_lines = [raw_lines]
        objetos = tuple(
            LineaOcr(
                texto=str(item["t"]).strip(),
                x=float(item["x"]),
                y=float(item["y"]),
                ancho=float(item["w"]),
                alto=float(item["h"]),
            )
            for item in raw_lines
            if str(item.get("t", "")).strip()
        )
        salida[ruta] = objetos
    return salida


def _extraer_unidad_pie(texto_ocr: str) -> str:
    """Extrae el identificador de unidad del pie si está presente."""
    m = re.search(r"\b(Units?\s*\d+(?:\s*[-–—]\s*\d+)?)\b", texto_ocr, flags=re.IGNORECASE)
    if m:
        return re.sub(r"\s+", " ", m.group(1)).strip().title()
    for frase in (
        "That's entertainment!",
        "It's a long story.",
        "It's really worth seeing!",
        "I like working with people.",
        "Only time will tell.",
    ):
        if frase.lower() in texto_ocr.lower():
            return frase
    return ""


def _limpiar_ruido_editorial(texto: str) -> str:
    limpio = texto
    limpio = re.sub(r"\bUnits?\s*\d+(?:\s*[-–—]\s*\d+)?", " ", limpio, flags=re.IGNORECASE)
    limpio = re.sub(r"\bUnit\s+[Il]O\b", " ", limpio, flags=re.IGNORECASE)
    limpio = re.sub(r"\bCD\s*\d+\s*:\s*\d+", " ", limpio, flags=re.IGNORECASE)
    limpio = re.sub(r"\b(?:VRB|T)\s*-\s*\d+(?:/\d+)?", " ", limpio, flags=re.IGNORECASE)
    limpio = re.sub(r"(?:^|\s)\d{1,2}\.(?=\s)", " ", limpio)
    return limpio.strip()


def extraer_numero_libro(texto_ocr: str, lado: str, solo_pastilla: bool = False) -> tuple[int | None, int]:
    """Extrae el número real de página del libro y su puntaje de confianza."""
    if not texto_ocr:
        return None, 0

    texto = texto_ocr.strip()
    pista_pie = bool(_extraer_unidad_pie(texto) or re.search(r"progress check", texto, flags=re.IGNORECASE))
    limpio = _limpiar_ruido_editorial(texto)
    candidatos = [int(m.group(0)) for m in re.finditer(r"\b(\d{1,3})\b", limpio) if 1 <= int(m.group(0)) <= 999]
    if not candidatos:
        return None, 0

    if solo_pastilla:
        if len(candidatos) == 1:
            return candidatos[0], 100
        return (candidatos[0] if lado == "izquierda" else candidatos[-1]), 88

    numero = candidatos[0] if lado == "izquierda" else candidatos[-1]
    if lado == "izquierda" and len(candidatos) > 1 and re.search(r"\bUnits?\b", texto, flags=re.IGNORECASE):
        numero = candidatos[-1]

    puntaje = 55
    if pista_pie:
        puntaje += 30
    if re.fullmatch(r"\d{1,3}", limpio):
        puntaje += 25
    elif (lado == "izquierda" and re.match(r"^\d{1,3}\b", limpio)) or (
        lado == "derecha" and re.search(r"\b\d{1,3}$", limpio)
    ):
        puntaje += 15
    if numero >= 10:
        puntaje += 5
    return numero, puntaje


def _agrupar_runs(indices: list[int], max_gap: int = 2) -> list[tuple[int, int]]:
    runs: list[list[int]] = []
    for idx in indices:
        if not runs or idx > runs[-1][1] + max_gap:
            runs.append([idx, idx])
        else:
            runs[-1][1] = idx
    return [(r[0], r[1]) for r in runs]


def aislar_digitos_pastilla(esquina_orig: Image.Image, lado: str = "izquierda") -> Image.Image | None:
    """Aísla únicamente los dígitos claros dentro de la pastilla negra, descartando bordes de escáner."""
    gray = esquina_orig.convert("L")
    gw, gh = gray.size
    px = gray.load()

    dark_rows = [
        y for y in range(gh)
        if sum(1 for x in range(gw) if px[x, y] < 115) > gw * 0.12
    ]
    if not dark_rows:
        return None

    y_runs = [r for r in _agrupar_runs(dark_rows, max_gap=2) if (r[1] - r[0] + 1) >= 12]
    if not y_runs:
        return None

    mejor_caja: tuple[int, int, int, int, int] | None = None
    for y1, y2 in y_runs:
        # Regla 1: descartar bordes físicos del escáner pegados abajo
        if y2 >= gh - 4:
            continue
        bh = y2 - y1 + 1
        min_osc = max(3, int(bh * 0.18))
        pill_cols = [
            x for x in range(gw)
            if sum(1 for y in range(y1, y2 + 1) if px[x, y] < 125) >= min_osc
        ]
        if not pill_cols:
            continue
        x_runs = [r for r in _agrupar_runs(pill_cols, max_gap=6) if (r[1] - r[0] + 1) >= 18]
        if not x_runs:
            continue
        x1, x2 = max(x_runs, key=lambda r: r[1] - r[0])
        ancho_pill = x2 - x1 + 1
        # Regla 2: la pastilla nunca supera el 72% del ancho de la esquina
        if ancho_pill > gw * 0.72:
            continue

        # Ignorar posible sombra de encuadernación en los primeros/últimos 14px del borde exterior
        x_ini_busq = max(x1 + 2, 16) if lado == "izquierda" else x1 + 2
        x_fin_busq = x2 - 2 if lado == "izquierda" else min(x2 - 2, gw - 16)
        if x_fin_busq <= x_ini_busq:
            continue

        xs_claros = [
            xx
            for xx in range(x_ini_busq, x_fin_busq + 1)
            for yy in range(y1 + 2, max(y1 + 3, y2 - 1))
            if px[xx, yy] > 150
        ]
        if len(xs_claros) < 10:
            continue

        # Usar el ancho completo de la pastilla cuando es corta o su mitad interior cuando es barra larga
        if ancho_pill > 95:
            if lado == "izquierda":
                dx1 = max(x1 + 1, x2 - 90)
                dx2 = x2
            else:
                dx1 = x1 + 1
                dx2 = min(x2, x1 + 90)
        else:
            dx1, dx2 = x1 + 1, x2

        claros = len(xs_claros)
        if mejor_caja is None or claros > mejor_caja[4]:
            mejor_caja = (dx1, y1 + 1, dx2, y2, claros)

    if mejor_caja is None:
        return None

    cx1, cy1, cx2, cy2, _ = mejor_caja
    sub = gray.crop((cx1, cy1, max(cx1 + 2, cx2), max(cy1 + 2, cy2)))
    inv = ImageOps.invert(sub)
    inv = ImageOps.autocontrast(inv, cutoff=1)
    padded = ImageOps.expand(inv, border=36, fill=255)
    return padded.resize(
        (int(padded.width * 2.5), int(padded.height * 2.5)),
        Image.Resampling.BICUBIC,
    ).convert("RGB")


class MotorWindowsOcrMd:
    """Motor local que detecta número real y extrae líneas con coordenadas."""

    nombre = "windows_ocr"

    def procesar_lote(
        self,
        imagenes_por_hoja: list[tuple[int, bytes]],
        opciones: OpcionesSmartMd,
    ) -> list[ResultadoOcrHoja]:
        if opciones.lado_esperado not in LADOS_VALIDOS:
            raise ValueError(f"Lado inválido: {opciones.lado_esperado}")
        if opciones.progreso not in MODOS_PROGRESO:
            raise ValueError(f"Modo de progreso inválido: {opciones.progreso}")

        lados = ("izquierda", "derecha") if opciones.lado_esperado == "auto" else (opciones.lado_esperado,)

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp = Path(tmp_dir)
            rutas_p1: list[Path] = []
            cands_hoja: dict[int, list[tuple[int, str, Path, Image.Image]]] = {}
            imgs_crudas: dict[int, Image.Image] = {}

            for hoja_pdf, data in imagenes_por_hoja:
                im = Image.open(BytesIO(data)).convert("RGB")
                imgs_crudas[hoja_pdf] = im
                rots = (90, 270) if (opciones.enderezar_hojas and im.width > im.height) else (0,)
                cands_hoja[hoja_pdf] = []

                for rot in rots:
                    im_r = im.rotate(rot, expand=True) if rot else im
                    w, h = im_r.size
                    y_tira = int(h * 0.92)
                    y_pill = int(h * 0.89)
                    for lado in lados:
                        x1 = 0 if lado == "izquierda" else int(w * 0.64)
                        x2 = int(w * 0.36) if lado == "izquierda" else w
                        tira = ImageOps.invert(im_r.crop((x1, y_tira, x2, h)))
                        pill_src = im_r.crop((x1, y_pill, x2, h))
                        r_p1 = (tmp / f"p1_h{hoja_pdf:03d}_r{rot}_{lado}.png").resolve()
                        tira.save(r_p1)
                        rutas_p1.append(r_p1)
                        cands_hoja[hoja_pdf].append((rot, lado, r_p1, pill_src))

            ocr_p1 = _ejecutar_ocr_texto(rutas_p1, tmp, "p1")

            mejor_p1: dict[int, tuple[int | None, int, int, str, str, str]] = {}
            for hoja_pdf, cands in cands_hoja.items():
                best: tuple[int | None, int, int, str, str, str] = (
                    None,
                    0,
                    cands[0][0],
                    "indeterminado",
                    "",
                    "",
                )
                for rot, lado, r_p1, _ in cands:
                    txt = ocr_p1.get(r_p1, "")
                    uni = _extraer_unidad_pie(txt)
                    num, sc = extraer_numero_libro(txt, lado, solo_pastilla=False)
                    if num is not None and sc > best[1]:
                        best = (num, sc, rot, lado, txt, uni)
                    elif best[0] is None and uni and not best[5]:
                        best = (None, 0, rot, lado, txt, uni)
                mejor_p1[hoja_pdf] = best

            orden = [h for h, _ in imagenes_por_hoja]
            rutas_p2: list[Path] = []
            mapa_p2: list[tuple[int, int, str, Path, bool]] = []

            for idx, hoja_pdf in enumerate(orden):
                b = mejor_p1[hoja_pdf]
                anomala = False
                if b[0] is not None and len(orden) >= 3:
                    prev_n = mejor_p1[orden[idx - 1]][0] if idx > 0 else None
                    next_n = mejor_p1[orden[idx + 1]][0] if idx + 1 < len(orden) else None
                    if prev_n is not None and next_n is not None:
                        lo, hi = min(prev_n, next_n), max(prev_n, next_n)
                        if not (lo <= b[0] <= hi) and abs(hi - lo) <= 10:
                            anomala = True

                if b[0] is None or b[1] < 80 or anomala:
                    for rot, lado, _, pill_src in cands_hoja[hoja_pdf]:
                        rec = aislar_digitos_pastilla(pill_src, lado=lado)
                        if rec is not None:
                            r_p2 = (tmp / f"p2_h{hoja_pdf:03d}_r{rot}_{lado}.png").resolve()
                            rec.save(r_p2)
                            rutas_p2.append(r_p2)
                            mapa_p2.append((hoja_pdf, rot, lado, r_p2, anomala))

            ocr_p2 = _ejecutar_ocr_texto(rutas_p2, tmp, "p2")

            # Preparar imágenes completas ya enderezadas y limpias para OCR de Markdown
            info_num: dict[int, tuple[int | None, str, str, int, str]] = {}
            rutas_paginas: list[Path] = []
            mapa_paginas: dict[int, tuple[Path, int, int]] = {}

            for idx, hoja_pdf in enumerate(orden):
                b_num, b_sc, b_rot, b_lado, _, b_uni = mejor_p1[hoja_pdf]
                metodo = "tira_invertida" if b_num is not None else "sin_numero"

                for h_id, rot, lado, r_p2, anomala in mapa_p2:
                    if h_id != hoja_pdf:
                        continue
                    txt2 = ocr_p2.get(r_p2, "")
                    num2, sc2 = extraer_numero_libro(txt2, lado, solo_pastilla=True)
                    if num2 is not None and (sc2 > b_sc or (anomala and num2 != b_num)):
                        b_num, b_sc, b_rot, b_lado = num2, sc2, rot, lado
                        metodo = "pastilla_aislada"

                # Si el OCR truncó el primer dígito (ej. leyó '20' para '120' entre 118 y 122), restaurarlo
                if b_num is not None and 0 < idx < len(orden) - 1:
                    prev_n = mejor_p1[orden[idx - 1]][0]
                    next_n = mejor_p1[orden[idx + 1]][0]
                    if prev_n is not None and next_n is not None and abs(next_n - prev_n) == 4:
                        esperado = (prev_n + next_n) // 2
                        if esperado != b_num and str(esperado).endswith(str(b_num)):
                            b_num = esperado
                            metodo = "digito_restaurado"

                info_num[hoja_pdf] = (b_num, b_uni, b_lado, b_rot, metodo)

                im_base = imgs_crudas[hoja_pdf]
                im_enderezada = im_base.rotate(b_rot, expand=True) if b_rot else im_base
                if opciones.limpiar_grafito:
                    im_enderezada = limpiar_grafito_y_trasluz(im_enderezada)

                r_full = (tmp / f"full_h{hoja_pdf:03d}.png").resolve()
                im_enderezada.save(r_full)
                rutas_paginas.append(r_full)
                mapa_paginas[hoja_pdf] = (r_full, im_enderezada.width, im_enderezada.height)

            ocr_full = _ejecutar_ocr_cajas(rutas_paginas, tmp)

            salida_final: list[ResultadoOcrHoja] = []
            for hoja_pdf, _ in imagenes_por_hoja:
                b_num, b_uni, b_lado, b_rot, metodo = info_num[hoja_pdf]
                r_full, pw, ph = mapa_paginas[hoja_pdf]
                lineas = ocr_full.get(r_full, ())
                salida_final.append(
                    ResultadoOcrHoja(
                        hoja_pdf=hoja_pdf,
                        pagina_libro=b_num,
                        unidad_pie=b_uni,
                        lado_detectado=b_lado,
                        rotacion_aplicada=b_rot,
                        metodo_numero=metodo,
                        ancho_pagina=pw,
                        alto_pagina=ph,
                        lineas=lineas,
                    )
                )

            return salida_final
