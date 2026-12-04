"""Registro de motores de detección OCR disponibles para libros Smart."""

from collections.abc import Callable

from pdf_por_hoja_smart.contratos import DetectorNumeroSmart
from pdf_por_hoja_smart.motores.windows_ocr_smart import DetectorWindowsOcrSmart

MOTORES_DISPONIBLES: dict[str, Callable[[], DetectorNumeroSmart]] = {
    "windows_ocr": DetectorWindowsOcrSmart,
}


def listar_motores() -> tuple[str, ...]:
    """Devuelve los identificadores de detectores registrados."""
    return tuple(sorted(MOTORES_DISPONIBLES))


def crear_motor(nombre: str) -> DetectorNumeroSmart:
    """Instancia el detector solicitado según el registro interno."""
    clave = nombre.strip().lower()
    fabrica = MOTORES_DISPONIBLES.get(clave)
    if fabrica is None:
        disponibles = ", ".join(listar_motores())
        raise ValueError(
            f"Motor '{nombre}' no registrado. Motores disponibles: {disponibles}."
        )
    return fabrica()
