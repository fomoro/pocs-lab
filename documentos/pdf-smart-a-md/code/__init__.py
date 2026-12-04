"""Paquete para convertir libros Smart en PDF a hojas numeradas en PDF y Markdown."""

from pdf_smart_a_md.contratos import (
    LADOS_VALIDOS,
    MODOS_PROGRESO,
    LineaOcr,
    MotorSmartMd,
    OpcionesSmartMd,
    ResultadoArchivoSmartMd,
    ResultadoHojaSmartMd,
    ResultadoLoteSmartMd,
    ResultadoOcrHoja,
)
from pdf_smart_a_md.servicio import (
    convertir_smart_archivo,
    convertir_smart_ruta,
    resolver_pdfs_entrada,
)

__all__ = [
    "LADOS_VALIDOS",
    "MODOS_PROGRESO",
    "LineaOcr",
    "MotorSmartMd",
    "OpcionesSmartMd",
    "ResultadoArchivoSmartMd",
    "ResultadoHojaSmartMd",
    "ResultadoLoteSmartMd",
    "ResultadoOcrHoja",
    "convertir_smart_archivo",
    "convertir_smart_ruta",
    "resolver_pdfs_entrada",
]
