"""Paquete público de pdf-smart-a-md-v2 (pipeline multi-pasada local)."""

from pdf_smart_a_md_v2.contratos import (
    LADOS_VALIDOS,
    METODOS_NUMERO,
    MODOS_PROGRESO,
    CasillaDetectada,
    GrillaCasillas,
    LineaOcr,
    MotorExtraccionSmart,
    OpcionesSmartV2,
    RefinadorMarkdownOpcional,
    ResultadoArchivoSmartV2,
    ResultadoHojaSmartV2,
    ResultadoLoteSmartV2,
    ResultadoPasadasHoja,
    ZonaVisual,
)
from pdf_smart_a_md_v2.servicio import (
    convertir_smart_archivo,
    convertir_smart_ruta,
    crear_motor,
    listar_motores,
    resolver_pdfs_entrada,
)

__all__ = [
    "LADOS_VALIDOS",
    "METODOS_NUMERO",
    "MODOS_PROGRESO",
    "CasillaDetectada",
    "GrillaCasillas",
    "LineaOcr",
    "MotorExtraccionSmart",
    "OpcionesSmartV2",
    "RefinadorMarkdownOpcional",
    "ResultadoArchivoSmartV2",
    "ResultadoHojaSmartV2",
    "ResultadoLoteSmartV2",
    "ResultadoPasadasHoja",
    "ZonaVisual",
    "convertir_smart_archivo",
    "convertir_smart_ruta",
    "crear_motor",
    "listar_motores",
    "resolver_pdfs_entrada",
]
