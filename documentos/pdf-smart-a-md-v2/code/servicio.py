"""Servicio de exportación y auditoría por hoja para pdf-smart-a-md-v2."""

import csv
from pathlib import Path

from pypdf import PdfReader, PdfWriter

from pdf_smart_a_md_v2.contratos import (
    MotorExtraccionSmart,
    OpcionesSmartV2,
    RefinadorMarkdownOpcional,
    ResultadoArchivoSmartV2,
    ResultadoHojaSmartV2,
    ResultadoLoteSmartV2,
    ResultadoPasadasHoja,
)
from pdf_smart_a_md_v2.motor_multipasada import MotorLocalMultipasada
from pdf_smart_a_md_v2.pasadas.pasada4_ensamblador_md import ensamblar_markdown_hoja

_MOTORES_REGISTRADOS = {
    "local_multipasada": MotorLocalMultipasada,
}


def listar_motores() -> tuple[str, ...]:
    return tuple(_MOTORES_REGISTRADOS.keys())


def crear_motor(nombre: str = "local_multipasada") -> MotorExtraccionSmart:
    if nombre not in _MOTORES_REGISTRADOS:
        raise ValueError(f"Motor desconocido: '{nombre}'. Válidos: {listar_motores()}")
    return _MOTORES_REGISTRADOS[nombre]()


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


def _construir_identificador_base(datos: ResultadoPasadasHoja, usados: dict[str, int]) -> str:
    if datos.pagina_libro is not None:
        base = f"{datos.pagina_libro:03d}"
    elif datos.identificador_preliminar:
        base = datos.identificador_preliminar
    else:
        base = f"sin_numero_{datos.hoja_pdf:02d}"

    conteo = usados.get(base, 0) + 1
    usados[base] = conteo
    return base if conteo == 1 else f"{base}_dup{conteo}"


def convertir_smart_archivo(
    ruta_entrada: Path | str,
    opciones: OpcionesSmartV2 | None = None,
    motor: MotorExtraccionSmart | None = None,
    refinador: RefinadorMarkdownOpcional | None = None,
) -> ResultadoArchivoSmartV2:
    """Convierte un PDF Smart generando pdf/NNN.pdf, md/NNN.md e indice.csv auditado."""
    config = opciones or OpcionesSmartV2()
    pdfs = resolver_pdfs_entrada(ruta_entrada)
    if len(pdfs) != 1 or not Path(ruta_entrada).expanduser().resolve().is_file():
        raise ValueError("convertir_smart_archivo espera un único archivo PDF.")

    archivo = pdfs[0]
    raiz_salida = (
        config.carpeta_salida.expanduser().resolve()
        if config.carpeta_salida is not None
        else archivo.parent
    )
    carpeta_libro = raiz_salida / archivo.stem
    carpeta_pdf = carpeta_libro / "pdf"
    carpeta_md = carpeta_libro / "md"
    carpeta_md.mkdir(parents=True, exist_ok=True)
    if config.guardar_pdf:
        carpeta_pdf.mkdir(parents=True, exist_ok=True)

    lector = PdfReader(str(archivo))
    if len(lector.pages) == 0:
        raise ValueError(f"El PDF no contiene páginas: {archivo}")

    imagenes_por_hoja: list[tuple[int, bytes]] = []
    for idx, pagina in enumerate(lector.pages, start=1):
        if not pagina.images:
            raise RuntimeError(f"La hoja {idx} de '{archivo.name}' no contiene imagen raster.")
        imagenes_por_hoja.append((idx, pagina.images[0].data))

    motor_activo = motor or crear_motor(config.motor)
    resultados_pasadas = motor_activo.procesar_lote(imagenes_por_hoja, config)

    usados: dict[str, int] = {}
    hojas_exportadas: list[ResultadoHojaSmartV2] = []

    for idx, datos in enumerate(resultados_pasadas):
        id_base = _construir_identificador_base(datos, usados)
        ruta_pdf: Path | None = None

        if config.guardar_pdf:
            escritor = PdfWriter()
            pagina = escritor.add_page(lector.pages[idx])
            if config.enderezar_hojas and datos.rotacion_aplicada in (90, 270):
                angulo_pdf = (360 - datos.rotacion_aplicada) % 360
                pagina.rotate(angulo_pdf)
                pagina.transfer_rotation_to_content()

            ruta_pdf = carpeta_pdf / f"{id_base}.pdf"
            with ruta_pdf.open("wb") as fp:
                escritor.write(fp)

        contenido_md = ensamblar_markdown_hoja(datos)
        if refinador is not None:
            contenido_md = refinador.refinar(contenido_md, datos)

        ruta_md = carpeta_md / f"{id_base}.md"
        ruta_md.write_text(contenido_md, encoding="utf-8")

        hojas_exportadas.append(
            ResultadoHojaSmartV2(
                datos=datos,
                identificador_archivo=id_base,
                archivo_pdf=ruta_pdf,
                archivo_md=ruta_md,
            )
        )

        if config.progreso == "texto":
            print(
                f"[{archivo.name}] hoja {datos.hoja_pdf} -> {id_base} "
                f"(crudo={datos.numero_ocr_crudo}, metodo={datos.metodo_numero}, "
                f"rot={datos.rotacion_aplicada}°, casillas={sum(g.total_casillas for g in datos.grillas_casillas)})"
            )

    archivo_indice = carpeta_libro / "indice.csv"
    with archivo_indice.open("w", newline="", encoding="utf-8-sig") as csv_fp:
        writer = csv.writer(csv_fp)
        writer.writerow(
            [
                "hoja_pdf",
                "numero_ocr_crudo",
                "numero_final",
                "identificador_archivo",
                "metodo_numero",
                "unidad_pie",
                "lado_detectado",
                "rotacion_aplicada",
                "casillas_detectadas",
                "lineas_ocr",
                "archivo_pdf",
                "archivo_md",
            ]
        )
        for item in hojas_exportadas:
            d = item.datos
            writer.writerow(
                [
                    d.hoja_pdf,
                    "" if d.numero_ocr_crudo is None else d.numero_ocr_crudo,
                    "" if d.pagina_libro is None else d.pagina_libro,
                    item.identificador_archivo,
                    d.metodo_numero,
                    d.unidad_pie,
                    d.lado_detectado,
                    d.rotacion_aplicada,
                    sum(g.total_casillas for g in d.grillas_casillas),
                    len(d.lineas),
                    f"pdf/{item.archivo_pdf.name}" if item.archivo_pdf else "",
                    f"md/{item.archivo_md.name}",
                ]
            )

    return ResultadoArchivoSmartV2(
        archivo_entrada=archivo,
        carpeta_salida=carpeta_libro,
        carpeta_pdf=carpeta_pdf,
        carpeta_md=carpeta_md,
        hojas=tuple(hojas_exportadas),
        archivo_indice=archivo_indice,
        motor=motor_activo.nombre,
    )


def convertir_smart_ruta(
    ruta_entrada: Path | str,
    opciones: OpcionesSmartV2 | None = None,
    motor: MotorExtraccionSmart | None = None,
    refinador: RefinadorMarkdownOpcional | None = None,
) -> ResultadoLoteSmartV2:
    """Convierte uno o varios PDFs ejecutando las 4 pasadas por archivo."""
    config = opciones or OpcionesSmartV2()
    pdfs = resolver_pdfs_entrada(ruta_entrada)
    motor_activo = motor or crear_motor(config.motor)
    resultados = [
        convertir_smart_archivo(pdf, config, motor=motor_activo, refinador=refinador)
        for pdf in pdfs
    ]
    return ResultadoLoteSmartV2(resultados=tuple(resultados))
