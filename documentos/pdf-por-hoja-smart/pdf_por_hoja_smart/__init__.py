"""Paquete para dividir libros Smart en PDF detectando su número de página real."""

from pdf_por_hoja_smart.contratos import (
    LADOS_VALIDOS,
    MODOS_PROGRESO,
    DeteccionPaginaSmart,
    DetectorNumeroSmart,
    OpcionesSmart,
    ResultadoArchivoSmart,
    ResultadoHojaSmart,
    ResultadoLoteSmart,
)
from pdf_por_hoja_smart.servicio import (
    dividir_smart_archivo,
    dividir_smart_ruta,
    resolver_pdfs_entrada,
)

__all__ = [
    "LADOS_VALIDOS",
    "MODOS_PROGRESO",
    "DeteccionPaginaSmart",
    "DetectorNumeroSmart",
    "OpcionesSmart",
    "ResultadoArchivoSmart",
    "ResultadoHojaSmart",
    "ResultadoLoteSmart",
    "dividir_smart_archivo",
    "dividir_smart_ruta",
    "resolver_pdfs_entrada",
]
