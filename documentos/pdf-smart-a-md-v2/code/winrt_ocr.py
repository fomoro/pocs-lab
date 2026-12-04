"""Adaptador por lotes para el motor local Windows.Media.Ocr (WinRT)."""

import json
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from pdf_smart_a_md_v2.contratos import LineaOcr

_SCRIPT_OCR_WINRT = r"""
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


def _asegurar_script(tmp: Path) -> Path:
    script = tmp / "ocr_winrt_v2.ps1"
    if not script.exists():
        script.write_text(_SCRIPT_OCR_WINRT, encoding="utf-8")
    return script


def ejecutar_ocr_texto(rutas: list[Path], tmp: Path, etiqueta: str) -> dict[Path, str]:
    """Ejecuta OCR plano por lotes sobre recortes pequeños (pastillas e insignias)."""
    if not rutas:
        return {}
    script = _asegurar_script(tmp)
    manifest = tmp / f"manifest_txt_{etiqueta}.txt"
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
            clave, valor = lin.split("\t", 1)
            salida[Path(clave.strip()).resolve()] = valor.strip()
    return salida


def ejecutar_ocr_cajas(
    rutas: list[Path], tmp: Path, escala_inversa: float = 1.0
) -> dict[Path, tuple[LineaOcr, ...]]:
    """Ejecuta OCR espacial y reescala las cajas a la geometría original de la hoja."""
    if not rutas:
        return {}
    script = _asegurar_script(tmp)
    manifest = tmp / "manifest_boxes_v2.txt"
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
                x=round(float(item["x"]) * escala_inversa, 2),
                y=round(float(item["y"]) * escala_inversa, 2),
                ancho=round(float(item["w"]) * escala_inversa, 2),
                alto=round(float(item["h"]) * escala_inversa, 2),
            )
            for item in raw_lines
            if str(item.get("t", "")).strip()
        )
        salida[ruta] = objetos
    return salida


def crear_lienzo_anclado(
    recorte_gris_invertido: Image.Image, ancla: str = "Page", alto_objetivo: float = 50.0
) -> Image.Image:
    """Coloca una palabra ancla nítida junto a dígitos aislados para evitar omisiones en WinRT."""
    escala = alto_objetivo / max(1, recorte_gris_invertido.height)
    grande = recorte_gris_invertido.resize(
        (max(10, int(round(recorte_gris_invertido.width * escala))), max(12, int(round(recorte_gris_invertido.height * escala)))),
        Image.Resampling.BICUBIC,
    )
    lienzo = Image.new("RGB", (grande.width + 215, max(110, grande.height + 54)), (255, 255, 255))
    draw = ImageDraw.Draw(lienzo)
    try:
        fuente = ImageFont.truetype("arial.ttf", 45)
    except OSError:
        fuente = ImageFont.load_default()
    draw.text((24, (lienzo.height - 48) // 2), ancla, fill=(0, 0, 0), font=fuente)
    lienzo.paste(grande.convert("RGB"), (144, (lienzo.height - grande.height) // 2))
    return lienzo
