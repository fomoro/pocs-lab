"""Registro de motores de división de PDF disponibles en el proyecto."""

from collections.abc import Callable

from pdf_por_hoja.contratos import MotorDivisionPdf
from pdf_por_hoja.motores.pypdf_local import MotorPypdfLocal

MOTORES_DISPONIBLES: dict[str, Callable[[], MotorDivisionPdf]] = {
    "pypdf": MotorPypdfLocal,
}


def listar_motores() -> tuple[str, ...]:
    """Devuelve los identificadores de motores registrados."""
    return tuple(sorted(MOTORES_DISPONIBLES))


def crear_motor(nombre: str) -> MotorDivisionPdf:
    """Instancia el motor solicitado según el registro interno."""
    clave = nombre.strip().lower()
    fabrica = MOTORES_DISPONIBLES.get(clave)
    if fabrica is None:
        disponibles = ", ".join(listar_motores())
        raise ValueError(
            f"Motor '{nombre}' no registrado. Motores disponibles: {disponibles}."
        )
    return fabrica()
