"""Validaciones y orquestación para dividir PDFs por hoja."""

from pathlib import Path

from pdf_por_hoja.contratos import (
    MotorDivisionPdf,
    OpcionesDivision,
    ResultadoArchivoPdf,
    ResultadoLotePdf,
)
from pdf_por_hoja.motores import crear_motor


def resolver_pdfs_entrada(ruta_entrada: Path | str) -> list[Path]:
    """Obtiene la lista ordenada de PDFs desde un archivo o carpeta."""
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
    """Define la subcarpeta de salida aislada por nombre de PDF."""
    base = (
        carpeta_salida.expanduser().resolve()
        if carpeta_salida is not None
        else archivo_pdf.parent
    )
    return base / archivo_pdf.stem


def dividir_archivo(
    ruta_entrada: Path | str,
    opciones: OpcionesDivision | None = None,
    motor: MotorDivisionPdf | None = None,
) -> ResultadoArchivoPdf:
    """Valida el archivo de entrada y delega su división al motor activo."""
    config = opciones or OpcionesDivision()
    pdfs = resolver_pdfs_entrada(ruta_entrada)
    if len(pdfs) != 1 or not Path(ruta_entrada).expanduser().resolve().is_file():
        raise ValueError(
            "dividir_archivo espera un único archivo PDF; usa dividir_ruta para carpetas."
        )
    archivo = pdfs[0]
    destino = _resolver_carpeta_destino(archivo, config.carpeta_salida)
    motor_activo = motor or crear_motor(config.motor)
    return motor_activo.dividir(archivo, destino, config)


def dividir_ruta(
    ruta_entrada: Path | str,
    opciones: OpcionesDivision | None = None,
    motor: MotorDivisionPdf | None = None,
) -> ResultadoLotePdf:
    """Divide uno o varios PDFs creando una subcarpeta ordenada por cada archivo."""
    config = opciones or OpcionesDivision()
    pdfs = resolver_pdfs_entrada(ruta_entrada)
    motor_activo = motor or crear_motor(config.motor)

    resultados: list[ResultadoArchivoPdf] = []
    for archivo in pdfs:
        destino = _resolver_carpeta_destino(archivo, config.carpeta_salida)
        resultados.append(motor_activo.dividir(archivo, destino, config))

    return ResultadoLotePdf(resultados=tuple(resultados))
