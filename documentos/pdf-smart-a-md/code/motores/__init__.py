"""Registro de motores OCR disponibles para pdf-smart-a-md."""

from collections.abc import Callable

from pdf_smart_a_md.contratos import MotorSmartMd
from pdf_smart_a_md.motores.windows_ocr_md import MotorWindowsOcrMd

MOTORES_DISPONIBLES: dict[str, Callable[[], MotorSmartMd]] = {
    "windows_ocr": MotorWindowsOcrMd,
}


def listar_motores() -> tuple[str, ...]:
    """Devuelve los identificadores de motores registrados."""
    return tuple(sorted(MOTORES_DISPONIBLES))


def crear_motor(nombre: str) -> MotorSmartMd:
    """Instancia el motor solicitado según el registro interno."""
    clave = nombre.strip().lower()
    fabrica = MOTORES_DISPONIBLES.get(clave)
    if fabrica is None:
        disponibles = ", ".join(listar_motores())
        raise ValueError(
            f"Motor '{nombre}' no registrado. Motores disponibles: {disponibles}."
        )
    return fabrica()
