"""Orquestación para dividir PDFs de Smart nombrándolos según su página real."""

import csv
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader, PdfWriter

from pdf_por_hoja_smart.contratos import (
    DeteccionPaginaSmart,
    DetectorNumeroSmart,
    OpcionesSmart,
    ResultadoArchivoSmart,
    ResultadoHojaSmart,
    ResultadoLoteSmart,
)
from pdf_por_hoja_smart.motores import crear_motor


def resolver_pdfs_entrada(ruta_entrada: Path | str) -> list[Path]:
    """Obtiene la lista ordenada de archivos .pdf desde un archivo o carpeta."""
    ruta = Path(ruta_entrada).expanduser().resolve()
    if not ruta.exists():
        raise FileNotFoundError(f"No existe la ruta de entrada: {ruta}")

    if ruta.is_file():
        if ruta.suffix.lower() != ".pdf":
            raise ValueError(f"El archivo debe tener extensión .pdf: {ruta}")
        return [ruta]

    if ruta.is_dir():
        pdfs = sorted(
            (p for p in ruta.iterdir() if p.is_file() and p.suffix.lower() == ".pdf"),
            key=lambda p: p.name.lower(),
        )
        if not pdfs:
            raise ValueError(f"No se encontraron archivos .pdf en la carpeta: {ruta}")
        return pdfs

    raise ValueError(f"Ruta de entrada no válida: {ruta}")


def _resolver_carpeta_destino(archivo_pdf: Path, carpeta_salida: Path | None) -> Path:
    """Define una subcarpeta de salida aislada por nombre de archivo PDF."""
    base = (
        carpeta_salida.expanduser().resolve()
        if carpeta_salida is not None
        else archivo_pdf.parent
    )
    return base / archivo_pdf.stem


def _crear_etiqueta_pagina(ancho: float, alto: float, texto: str, lado: str) -> object:
    """Genera una capa PDF transparente opcional con el número de página detectado."""
    from reportlab.lib import colors
    from reportlab.pdfbase.pdfmetrics import stringWidth
    from reportlab.pdfgen import canvas

    escala = min(max(min(ancho, alto) / 612.0, 0.8), 1.6)
    fuente = round(9.5 * escala, 2)
    pad_x = 7.0 * escala
    pad_y = 4.0 * escala
    margen = 14.0 * escala

    ancho_texto = stringWidth(texto, "Helvetica-Bold", fuente)
    ancho_caja = ancho_texto + (pad_x * 2.0)
    alto_caja = fuente + (pad_y * 2.0)

    cx = margen if lado == "izquierda" else max(4.0, ancho - ancho_caja - margen)
    cy = max(4.0, alto - alto_caja - margen)

    buf = BytesIO()
    lienzo = canvas.Canvas(buf, pagesize=(ancho, alto))
    lienzo.setFillColor(colors.Color(1, 1, 1, alpha=0.92))
    lienzo.setStrokeColor(colors.Color(0.75, 0.78, 0.82, alpha=0.9))
    lienzo.setLineWidth(0.6)
    lienzo.roundRect(cx, cy, ancho_caja, alto_caja, 4.0 * escala, stroke=1, fill=1)
    lienzo.setFillColor(colors.Color(0.08, 0.16, 0.24))
    lienzo.setFont("Helvetica-Bold", fuente)
    lienzo.drawString(cx + pad_x, cy + pad_y + (1.2 * escala), texto)
    lienzo.save()

    buf.seek(0)
    return PdfReader(buf).pages[0]


def _construir_nombre_hoja(
    deteccion: DeteccionPaginaSmart,
    stem: str,
    usados: dict[str, int],
) -> str:
    """Genera un nombre único ordenado por número real de libro (o respaldo seguro)."""
    if deteccion.pagina_libro is not None:
        base = f"{deteccion.pagina_libro:03d}_{stem}"
    else:
        base = f"sin_numero_hoja_{deteccion.hoja_pdf:02d}_{stem}"

    conteo = usados.get(base, 0) + 1
    usados[base] = conteo
    if conteo == 1:
        return f"{base}.pdf"
    return f"{base}_dup{conteo}.pdf"


def dividir_smart_archivo(
    ruta_entrada: Path | str,
    opciones: OpcionesSmart | None = None,
    detector: DetectorNumeroSmart | None = None,
) -> ResultadoArchivoSmart:
    """Detecta los números de libro por hoja y exporta cada hoja en un PDF propio."""
    config = opciones or OpcionesSmart()
    pdfs = resolver_pdfs_entrada(ruta_entrada)
    if len(pdfs) != 1 or not Path(ruta_entrada).expanduser().resolve().is_file():
        raise ValueError("dividir_smart_archivo espera un único archivo PDF.")

    archivo = pdfs[0]
    destino = _resolver_carpeta_destino(archivo, config.carpeta_salida)
    destino.mkdir(parents=True, exist_ok=True)

    lector = PdfReader(str(archivo))
    if len(lector.pages) == 0:
        raise ValueError(f"El PDF no contiene páginas: {archivo}")

    imagenes_por_hoja: list[tuple[int, bytes]] = []
    for idx, pagina in enumerate(lector.pages, start=1):
        if not pagina.images:
            raise RuntimeError(
                f"La hoja {idx} de '{archivo.name}' no contiene imagen raster para OCR."
            )
        imagenes_por_hoja.append((idx, pagina.images[0].data))

    motor_activo = detector or crear_motor(config.motor)
    detecciones = motor_activo.detectar_lote(imagenes_por_hoja, config)

    usados: dict[str, int] = {}
    hojas_exportadas: list[ResultadoHojaSmart] = []

    iterador = enumerate(detecciones)
    barra = None
    if config.progreso == "barra":
        try:
            from tqdm import tqdm

            barra = tqdm(
                iterador,
                total=len(detecciones),
                desc=archivo.stem[:26],
                unit="hoja",
            )
            iterador = barra
        except ImportError:
            barra = None

    try:
        for idx, det in iterador:
            escritor = PdfWriter()
            pagina = escritor.add_page(lector.pages[idx])

            # En Pillow rotate(90) es antihorario; en PDF rotate() es horario:
            # rot=90 (antihorario) equivale a rotate(270) horario; rot=270 equivale a rotate(90).
            if config.enderezar_hojas and det.rotacion_aplicada in (90, 270):
                angulo_pdf = (360 - det.rotacion_aplicada) % 360
                pagina.rotate(angulo_pdf)
                pagina.transfer_rotation_to_content()

            if config.estampar_etiqueta and det.pagina_libro is not None:
                caja = pagina.cropbox or pagina.mediabox
                capa = _crear_etiqueta_pagina(
                    float(caja.width),
                    float(caja.height),
                    f"Pág. {det.pagina_libro}",
                    det.lado_detectado,
                )
                pagina.merge_page(capa)

            nombre_archivo = _construir_nombre_hoja(det, archivo.stem, usados)
            ruta_hoja = destino / nombre_archivo
            with ruta_hoja.open("wb") as fp:
                escritor.write(fp)

            hojas_exportadas.append(ResultadoHojaSmart(deteccion=det, archivo_salida=ruta_hoja))
            if config.progreso == "texto":
                etiq = f"pág. {det.pagina_libro}" if det.pagina_libro is not None else "SIN NÚMERO"
                print(
                    f"[{archivo.name}] hoja {det.hoja_pdf} -> {etiq} "
                    f"({det.lado_detectado}, rot={det.rotacion_aplicada}°, {det.metodo}) -> {nombre_archivo}"
                )
    finally:
        if barra is not None:
            barra.close()

    archivo_indice = destino / "indice.csv"
    with archivo_indice.open("w", newline="", encoding="utf-8-sig") as csv_fp:
        writer = csv.writer(csv_fp)
        writer.writerow(
            [
                "hoja_pdf",
                "pagina_libro",
                "lado_detectado",
                "rotacion_aplicada",
                "metodo",
                "archivo_salida",
                "texto_ocr",
            ]
        )
        for item in hojas_exportadas:
            d = item.deteccion
            writer.writerow(
                [
                    d.hoja_pdf,
                    "" if d.pagina_libro is None else d.pagina_libro,
                    d.lado_detectado,
                    d.rotacion_aplicada,
                    d.metodo,
                    item.archivo_salida.name,
                    d.texto_ocr,
                ]
            )

    return ResultadoArchivoSmart(
        archivo_entrada=archivo,
        carpeta_salida=destino,
        hojas=tuple(hojas_exportadas),
        archivo_indice=archivo_indice,
        motor=motor_activo.nombre,
    )


def dividir_smart_ruta(
    ruta_entrada: Path | str,
    opciones: OpcionesSmart | None = None,
    detector: DetectorNumeroSmart | None = None,
) -> ResultadoLoteSmart:
    """Procesa uno o varios PDFs creando una subcarpeta e índice CSV por archivo."""
    config = opciones or OpcionesSmart()
    pdfs = resolver_pdfs_entrada(ruta_entrada)
    motor_activo = detector or crear_motor(config.motor)

    resultados = [
        dividir_smart_archivo(pdf, config, detector=motor_activo)
        for pdf in pdfs
    ]
    return ResultadoLoteSmart(resultados=tuple(resultados))
