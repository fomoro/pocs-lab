"""Implementación del motor de división y numeración de PDF usando pypdf + reportlab."""

from io import BytesIO
from pathlib import Path

from pdf_por_hoja.contratos import (
    MODOS_PROGRESO,
    POSICIONES_NUMERO,
    OpcionesDivision,
    ResultadoArchivoPdf,
)


def _formatear_etiqueta(plantilla: str, numero: int, total: int) -> str:
    """Formatea el texto de numeración usando {n} y {total}."""
    try:
        return plantilla.format(n=numero, total=total)
    except (KeyError, IndexError, ValueError) as exc:
        raise ValueError(
            f"Formato de etiqueta inválido '{plantilla}'. Usa marcadores {{n}} y {{total}}."
        ) from exc


def _calcular_coordenadas(
    posicion: str,
    x0: float,
    y0: float,
    ancho: float,
    alto: float,
    ancho_caja: float,
    alto_caja: float,
    margen: float,
) -> tuple[float, float]:
    """Calcula la esquina inferior izquierda de la etiqueta dentro de la página."""
    if posicion not in POSICIONES_NUMERO:
        disponibles = ", ".join(POSICIONES_NUMERO)
        raise ValueError(f"Posición '{posicion}' no válida. Opciones: {disponibles}.")

    if posicion.endswith("derecha"):
        x = x0 + ancho - ancho_caja - margen
    elif posicion.endswith("izquierda"):
        x = x0 + margen
    else:
        x = x0 + (ancho - ancho_caja) / 2.0

    if posicion.startswith("superior"):
        y = y0 + alto - alto_caja - margen
    else:
        y = y0 + margen

    return max(x0 + 4.0, x), max(y0 + 4.0, y)


def _crear_capa_numero(
    x0: float,
    y0: float,
    ancho: float,
    alto: float,
    texto: str,
    posicion: str,
) -> object:
    """Genera en memoria una página PDF transparente con la etiqueta numerada."""
    from pypdf import PdfReader
    from reportlab.lib import colors
    from reportlab.pdfbase.pdfmetrics import stringWidth
    from reportlab.pdfgen import canvas

    escala = min(max(min(ancho, alto) / 612.0, 0.8), 1.6)
    tamano_fuente = round(9.5 * escala, 2)
    pad_x = 7.0 * escala
    pad_y = 4.0 * escala
    margen = 14.0 * escala

    ancho_texto = stringWidth(texto, "Helvetica-Bold", tamano_fuente)
    ancho_caja = ancho_texto + (pad_x * 2.0)
    alto_caja = tamano_fuente + (pad_y * 2.0)

    cx, cy = _calcular_coordenadas(
        posicion=posicion,
        x0=x0,
        y0=y0,
        ancho=ancho,
        alto=alto,
        ancho_caja=ancho_caja,
        alto_caja=alto_caja,
        margen=margen,
    )

    buffer = BytesIO()
    lienzo = canvas.Canvas(buffer, pagesize=(x0 + ancho, y0 + alto))
    lienzo.setFillColor(colors.Color(1, 1, 1, alpha=0.92))
    lienzo.setStrokeColor(colors.Color(0.75, 0.78, 0.82, alpha=0.9))
    lienzo.setLineWidth(0.6)
    lienzo.roundRect(cx, cy, ancho_caja, alto_caja, 4.0 * escala, stroke=1, fill=1)

    lienzo.setFillColor(colors.Color(0.08, 0.16, 0.24))
    lienzo.setFont("Helvetica-Bold", tamano_fuente)
    lienzo.drawString(cx + pad_x, cy + pad_y + (1.2 * escala), texto)
    lienzo.save()

    buffer.seek(0)
    return PdfReader(buffer).pages[0]


class MotorPypdfLocal:
    """Motor local basado en pypdf y reportlab sin dependencias externas."""

    nombre = "pypdf"

    def dividir(
        self,
        ruta_entrada: Path,
        carpeta_destino: Path,
        opciones: OpcionesDivision,
    ) -> ResultadoArchivoPdf:
        """Divide un PDF hoja por hoja estampando su numeración en cada página."""
        if opciones.progreso not in MODOS_PROGRESO:
            disponibles = ", ".join(MODOS_PROGRESO)
            raise ValueError(
                f"Modo de progreso '{opciones.progreso}' inválido. Opciones: {disponibles}."
            )
        if opciones.posicion not in POSICIONES_NUMERO:
            disponibles = ", ".join(POSICIONES_NUMERO)
            raise ValueError(
                f"Posición '{opciones.posicion}' no válida. Opciones: {disponibles}."
            )

        from pypdf import PdfReader, PdfWriter

        lector = PdfReader(str(ruta_entrada))
        total_paginas = len(lector.pages)
        if total_paginas == 0:
            raise ValueError(f"El PDF no contiene páginas: {ruta_entrada}")

        ancho_digitos = max(2, len(str(total_paginas)))
        carpeta_destino.mkdir(parents=True, exist_ok=True)
        archivos_generados: list[Path] = []

        iterador = range(total_paginas)
        barra = None
        if opciones.progreso == "barra":
            try:
                from tqdm import tqdm

                barra = tqdm(
                    iterador,
                    total=total_paginas,
                    desc=ruta_entrada.stem[:28],
                    unit="hoja",
                )
                iterador = barra
            except ImportError:
                barra = None

        try:
            for indice in iterador:
                numero_pagina = indice + 1
                escritor = PdfWriter()
                pagina = escritor.add_page(lector.pages[indice])

                if (pagina.rotation or 0) % 360 != 0:
                    pagina.transfer_rotation_to_content()

                if opciones.incluir_numero:
                    caja = pagina.cropbox or pagina.mediabox
                    x0 = float(caja.left)
                    y0 = float(caja.bottom)
                    ancho = float(caja.width)
                    alto = float(caja.height)
                    etiqueta = _formatear_etiqueta(
                        opciones.formato_etiqueta, numero_pagina, total_paginas
                    )
                    capa = _crear_capa_numero(
                        x0=x0,
                        y0=y0,
                        ancho=ancho,
                        alto=alto,
                        texto=etiqueta,
                        posicion=opciones.posicion,
                    )
                    pagina.merge_page(capa)

                nombre_hoja = f"{ruta_entrada.stem}_hoja_{numero_pagina:0{ancho_digitos}d}.pdf"
                ruta_hoja = carpeta_destino / nombre_hoja
                with ruta_hoja.open("wb") as salida_fp:
                    escritor.write(salida_fp)

                archivos_generados.append(ruta_hoja)

                if opciones.progreso == "texto":
                    print(f"[{ruta_entrada.name}] {numero_pagina}/{total_paginas} -> {ruta_hoja.name}")
        finally:
            if barra is not None:
                barra.close()

        return ResultadoArchivoPdf(
            archivo_entrada=ruta_entrada,
            carpeta_salida=carpeta_destino,
            archivos_generados=tuple(archivos_generados),
            total_paginas=total_paginas,
            motor=self.nombre,
        )
