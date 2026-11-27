"""Registro de motores de transcripción disponibles en el proyecto."""

from collections.abc import Callable

from transcripcion_obs.contratos import MotorTranscripcion
from transcripcion_obs.motores.whisper_local import MotorWhisperLocal

MOTORES_DISPONIBLES: dict[str, Callable[[], MotorTranscripcion]] = {
    "whisper": MotorWhisperLocal,
}


def listar_motores() -> tuple[str, ...]:
    """Devuelve los identificadores de motores registrados."""
    return tuple(sorted(MOTORES_DISPONIBLES))


def crear_motor(nombre: str) -> MotorTranscripcion:
    """Instancia el motor solicitado según el registro interno."""
    clave = nombre.strip().lower()
    fabrica = MOTORES_DISPONIBLES.get(clave)
    if fabrica is None:
        disponibles = ", ".join(listar_motores())
        raise ValueError(
            f"Motor '{nombre}' no registrado. Motores disponibles: {disponibles}."
        )
    return fabrica()
