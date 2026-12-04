"""Detector de números de página para libros Smart usando Windows OCR nativo."""

import re
import subprocess
import tempfile
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageOps

from pdf_por_hoja_smart.contratos import (
    LADOS_VALIDOS,
    MODOS_PROGRESO,
    DeteccionPaginaSmart,
    OpcionesSmart,
)

_SCRIPT_OCR_PS = r"""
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
$paths = Get-Content -Path $manifest -Encoding UTF8
foreach ($path in $paths) {
    if ([string]::IsNullOrWhiteSpace($path)) { continue }
    $fs = [System.IO.File]::OpenRead($path)
    $stream = [System.IO.WindowsRuntimeStreamExtensions]::AsRandomAccessStream($fs)
    $decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $res = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
    Write-Output ($path + "`t" + ($res.Text -replace "[\r\n]+", " "))
    $stream.Dispose()
    $fs.Dispose()
}
"""


def _ejecutar_ocr_lote(rutas_imagenes: list[Path], carpeta_tmp: Path) -> dict[Path, str]:
    """Ejecuta Windows OCR en una sola llamada PowerShell para todo el lote de recortes."""
    if not rutas_imagenes:
        return {}

    script_path = carpeta_tmp / "ocr_batch.ps1"
    if not script_path.exists():
        script_path.write_text(_SCRIPT_OCR_PS, encoding="utf-8")

    manifest_path = carpeta_tmp / f"manifest_{len(rutas_imagenes)}.txt"
    manifest_path.write_text(
        "\n".join(str(p.resolve()) for p in rutas_imagenes),
        encoding="utf-8",
    )

    proc = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(script_path),
            str(manifest_path),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if proc.returncode != 0 and not proc.stdout.strip():
        raise RuntimeError(
            f"Falló la ejecución de Windows OCR: {proc.stderr.strip() or 'sin detalle'}"
        )

    resultados: dict[Path, str] = {}
    for linea in proc.stdout.splitlines():
        if "\t" not in linea:
            continue
        ruta_str, texto = linea.split("\t", 1)
        resultados[Path(ruta_str.strip()).resolve()] = texto.strip()
    return resultados


def _limpiar_ruido_editorial(texto: str) -> str:
    """Elimina códigos de libro, unidades y numerales de ejercicios antes de buscar página."""
    limpio = texto
    limpio = re.sub(r"\bUnits?\s*\d+(?:\s*[-–—]\s*\d+)?", " ", limpio, flags=re.IGNORECASE)
    limpio = re.sub(r"\bUnit\s+[Il]O\b", " ", limpio, flags=re.IGNORECASE)
    limpio = re.sub(r"\bCD\s*\d+\s*:\s*\d+", " ", limpio, flags=re.IGNORECASE)
    limpio = re.sub(r"\b(?:VRB|T)\s*-\s*\d+(?:/\d+)?", " ", limpio, flags=re.IGNORECASE)
    limpio = re.sub(r"(?:^|\s)\d{1,2}\.(?=\s)", " ", limpio)
    return limpio.strip()


def extraer_numero_libro(texto_ocr: str, lado: str, solo_pastilla: bool = False) -> tuple[int | None, int]:
    """Extrae el número de página del libro y devuelve (numero, puntaje_confianza)."""
    if not texto_ocr:
        return None, 0

    texto = texto_ocr.strip()
    tiene_pista_unit = bool(re.search(r"\bUnits?\b|entertainment|story|worth seeing|working|time will tell|progress check", texto, flags=re.IGNORECASE))

    limpio = _limpiar_ruido_editorial(texto)
    candidatos = [int(m.group(0)) for m in re.finditer(r"\b(\d{1,3})\b", limpio) if 1 <= int(m.group(0)) <= 999]
    if not candidatos:
        return None, 0

    if solo_pastilla:
        # En recorte quirúrgico de la pastilla esperamos el número directo
        if len(candidatos) == 1:
            return candidatos[0], 100
        return (candidatos[0] if lado == "izquierda" else candidatos[-1]), 85

    # En tira inferior de esquina: priorizar extremo correspondiente o presencia de pista editorial
    numero = candidatos[0] if lado == "izquierda" else candidatos[-1]
    # Si en izquierda viene "texto previo Unit 5 56", el número real suele estar al inicio o al final tras Unit
    if lado == "izquierda" and len(candidatos) > 1 and re.search(r"\bUnits?\b", texto, flags=re.IGNORECASE):
        numero = candidatos[-1]

    puntaje = 55
    if tiene_pista_unit:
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
    """Agrupa índices enteros en intervalos contiguos [inicio, fin]."""
    runs: list[list[int]] = []
    for idx in indices:
        if not runs or idx > runs[-1][1] + max_gap:
            runs.append([idx, idx])
        else:
            runs[-1][1] = idx
    return [(r[0], r[1]) for r in runs]


def aislar_pastilla_oscura(esquina_orig: Image.Image) -> Image.Image | None:
    """Detecta la pastilla oscura del número de página y la limpia sobre fondo blanco."""
    gray = esquina_orig.convert("L")
    w, h = gray.size
    px = gray.load()

    dark_rows = [
        y for y in range(h)
        if sum(1 for x in range(w) if px[x, y] < 115) > w * 0.12
    ]
    if not dark_rows:
        return None

    y_runs = [r for r in _agrupar_runs(dark_rows, max_gap=2) if (r[1] - r[0] + 1) >= 12]
    if not y_runs:
        return None

    mejor_caja: tuple[int, int, int, int, int] | None = None
    for y1, y2 in y_runs:
        bh = y2 - y1 + 1
        min_oscuros_col = max(3, int(bh * 0.18))
        pill_cols = [
            x for x in range(w)
            if sum(1 for y in range(y1, y2 + 1) if px[x, y] < 125) >= min_oscuros_col
        ]
        if not pill_cols:
            continue
        x_runs = [r for r in _agrupar_runs(pill_cols, max_gap=6) if (r[1] - r[0] + 1) >= 18]
        if not x_runs:
            continue
        x1, x2 = max(x_runs, key=lambda r: r[1] - r[0])
        # Contar píxeles claros (dígitos blancos dentro de la pastilla oscura)
        area = max(1, (x2 - x1 + 1) * bh)
        claros = sum(
            1
            for yy in range(y1 + 1, max(y1 + 2, y2))
            for xx in range(x1 + 1, max(x1 + 2, x2))
            if px[xx, yy] > 155
        )
        # Un borde negro de escáner no tiene dígitos blancos interiores; la pastilla sí
        if claros >= 12 and (claros / area) >= 0.015:
            if mejor_caja is None or claros > mejor_caja[4]:
                mejor_caja = (x1, y1, x2, y2, claros)

    if mejor_caja is None:
        return None

    x1, y1, x2, y2, _ = mejor_caja

    # Recortar 1px hacia adentro para evitar bordes sucios y conservar los dígitos blancos
    cx1 = min(x2, x1 + 1)
    cy1 = min(y2, y1 + 1)
    cx2 = max(cx1 + 1, x2)
    cy2 = max(cy1 + 1, y2)

    sub = gray.crop((cx1, cy1, cx2, cy2))
    inv = ImageOps.invert(sub)
    inv = ImageOps.autocontrast(inv, cutoff=1)
    padded = ImageOps.expand(inv, border=32, fill=255)
    return padded.resize((padded.width * 2, padded.height * 2), Image.Resampling.BICUBIC).convert("RGB")


class DetectorWindowsOcrSmart:
    """Detector desacoplado basado en recortes de esquina y Windows OCR nativo."""

    nombre = "windows_ocr"

    def detectar_lote(
        self,
        imagenes_por_hoja: list[tuple[int, bytes]],
        opciones: OpcionesSmart,
    ) -> list[DeteccionPaginaSmart]:
        """Detecta lado, rotación y número de libro para todas las hojas de un PDF."""
        if opciones.lado_esperado not in LADOS_VALIDOS:
            disponibles = ", ".join(LADOS_VALIDOS)
            raise ValueError(f"Lado '{opciones.lado_esperado}' inválido. Opciones: {disponibles}.")
        if opciones.progreso not in MODOS_PROGRESO:
            disponibles = ", ".join(MODOS_PROGRESO)
            raise ValueError(f"Modo de progreso '{opciones.progreso}' inválido. Opciones: {disponibles}.")

        lados_a_probar = (
            ("izquierda", "derecha")
            if opciones.lado_esperado == "auto"
            else (opciones.lado_esperado,)
        )

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp = Path(tmp_dir)
            rutas_pasada1: list[Path] = []
            # Mapa por hoja: lista de candidatos [(rotacion, lado, ruta_inv, esquina_ampliada)]
            candidatos_por_hoja: dict[int, list[tuple[int, str, Path, Image.Image]]] = {}

            for hoja_pdf, img_bytes in imagenes_por_hoja:
                im = Image.open(BytesIO(img_bytes))
                rotaciones = (90, 270) if (opciones.enderezar_hojas and im.width > im.height) else (0,)
                candidatos_por_hoja[hoja_pdf] = []

                for rot in rotaciones:
                    img_rot = im.rotate(rot, expand=True) if rot else im
                    w, h = img_rot.size
                    y_top_tira = int(h * 0.92)
                    y_top_pill = int(h * 0.89)

                    for lado in lados_a_probar:
                        x1 = 0 if lado == "izquierda" else int(w * 0.64)
                        x2 = int(w * 0.36) if lado == "izquierda" else w
                        esquina_tira = img_rot.crop((x1, y_top_tira, x2, h)).convert("RGB")
                        esquina_pill = img_rot.crop((x1, y_top_pill, x2, h)).convert("RGB")
                        esquina_inv = ImageOps.invert(esquina_tira)
                        ruta_inv = (tmp / f"p1_h{hoja_pdf:03d}_r{rot}_{lado}.png").resolve()
                        esquina_inv.save(ruta_inv)
                        rutas_pasada1.append(ruta_inv)
                        candidatos_por_hoja[hoja_pdf].append((rot, lado, ruta_inv, esquina_pill))

            ocr_p1 = _ejecutar_ocr_lote(rutas_pasada1, tmp)

            # Evaluar resultados de pasada 1 y detectar saltos anómalos frente a vecinas
            mejor_p1: dict[int, tuple[int | None, int, int, str, str]] = {}
            for hoja_pdf, cands in candidatos_por_hoja.items():
                best: tuple[int | None, int, int, str, str] = (None, 0, cands[0][0], "indeterminado", "")
                for rot, lado, ruta_inv, _ in cands:
                    txt = ocr_p1.get(ruta_inv, "")
                    num, score = extraer_numero_libro(txt, lado, solo_pastilla=False)
                    if num is not None and score > best[1]:
                        best = (num, score, rot, lado, txt)
                mejor_p1[hoja_pdf] = best

            orden_hojas = [h for h, _ in imagenes_por_hoja]
            rutas_pasada2: list[Path] = []
            mapa_p2: list[tuple[int, int, str, Path, bool]] = []

            for idx_h, hoja_pdf in enumerate(orden_hojas):
                best = mejor_p1[hoja_pdf]
                anomala = False
                if best[0] is not None and len(orden_hojas) >= 3:
                    prev_num = mejor_p1[orden_hojas[idx_h - 1]][0] if idx_h > 0 else None
                    next_num = mejor_p1[orden_hojas[idx_h + 1]][0] if idx_h + 1 < len(orden_hojas) else None
                    if prev_num is not None and next_num is not None:
                        low, high = min(prev_num, next_num), max(prev_num, next_num)
                        if not (low <= best[0] <= high) and abs(high - low) <= 10:
                            anomala = True

                if best[0] is None or best[1] < 80 or anomala:
                    for rot, lado, _, esquina_pill in candidatos_por_hoja[hoja_pdf]:
                        pastilla = aislar_pastilla_oscura(esquina_pill)
                        if pastilla is not None:
                            ruta_p2 = (tmp / f"p2_h{hoja_pdf:03d}_r{rot}_{lado}.png").resolve()
                            pastilla.save(ruta_p2)
                            rutas_pasada2.append(ruta_p2)
                            mapa_p2.append((hoja_pdf, rot, lado, ruta_p2, anomala))

            ocr_p2 = _ejecutar_ocr_lote(rutas_pasada2, tmp)

            detecciones: list[DeteccionPaginaSmart] = []
            for hoja_pdf, _ in imagenes_por_hoja:
                best_num, best_score, best_rot, best_lado, best_txt = mejor_p1[hoja_pdf]
                metodo = "tira_invertida" if best_num is not None else "sin_numero"

                for h_id, rot, lado, ruta_p2, anomala in mapa_p2:
                    if h_id != hoja_pdf:
                        continue
                    txt2 = ocr_p2.get(ruta_p2, "")
                    num2, score2 = extraer_numero_libro(txt2, lado, solo_pastilla=True)
                    if num2 is not None and (score2 > best_score or (anomala and num2 != best_num)):
                        best_num, best_score, best_rot, best_lado, best_txt = (
                            num2,
                            score2,
                            rot,
                            lado,
                            txt2,
                        )
                        metodo = "pastilla_aislada"

                # Si había texto en una rotación aunque no hubiera número, elegir esa rotación
                if best_num is None and len(candidatos_por_hoja[hoja_pdf]) > 1:
                    for rot, lado, ruta_inv, _ in candidatos_por_hoja[hoja_pdf]:
                        txt = ocr_p1.get(ruta_inv, "")
                        if re.search(r"\b(?:Unit|What|How|After)\b", txt, flags=re.IGNORECASE):
                            best_rot = rot
                            best_txt = txt
                            break

                detecciones.append(
                    DeteccionPaginaSmart(
                        hoja_pdf=hoja_pdf,
                        pagina_libro=best_num,
                        lado_detectado=best_lado,
                        rotacion_aplicada=best_rot,
                        texto_ocr=best_txt,
                        metodo=metodo,
                    )
                )

            return detecciones
