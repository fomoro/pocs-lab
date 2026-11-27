"""Orquestación y validaciones previas para la transcripción local."""

import shutil
from pathlib import Path

from transcripcion_obs.contratos import (
    MotorTranscripcion,
    OpcionesTranscripcion,
    ResultadoTranscripcion,
)
from transcripcion_obs.motores import crear_motor


def verificar_ffmpeg() -> str:
    """Comprueba que FFmpeg esté disponible en el PATH del sistema."""
    ruta_ffmpeg = shutil.which("ffmpeg")
    if ruta_ffmpeg is None:
        raise RuntimeError(
            "No se encontró 'ffmpeg' en el PATH. Instálalo antes de transcribir."
        )
    return ruta_ffmpeg


def transcribir_archivo(
    ruta_entrada: Path | str,
    opciones: OpcionesTranscripcion | None = None,
    motor: MotorTranscripcion | None = None,
) -> ResultadoTranscripcion:
    """Valida dependencias y delega la transcripción al motor configurado."""
    config = opciones or OpcionesTranscripcion()
    archivo = Path(ruta_entrada).expanduser().resolve()
    if not archivo.is_file():
        raise FileNotFoundError(f"No existe el archivo de entrada: {archivo}")

    verificar_ffmpeg()

    carpeta_salida = (
        config.carpeta_salida.expanduser().resolve()
        if config.carpeta_salida is not None
        else archivo.parent
    )
    carpeta_salida.mkdir(parents=True, exist_ok=True)

    motor_activo = motor or crear_motor(config.motor)
    return motor_activo.transcribir(archivo, carpeta_salida, config)
