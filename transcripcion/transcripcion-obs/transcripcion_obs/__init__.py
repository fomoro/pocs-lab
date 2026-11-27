"""Paquete principal de transcripción local para grabaciones de OBS."""

from transcripcion_obs.contratos import (
    FORMATOS_SALIDA,
    MotorTranscripcion,
    OpcionesTranscripcion,
    ResultadoTranscripcion,
)
from transcripcion_obs.servicio import transcribir_archivo, verificar_ffmpeg

__all__ = [
    "FORMATOS_SALIDA",
    "MotorTranscripcion",
    "OpcionesTranscripcion",
    "ResultadoTranscripcion",
    "transcribir_archivo",
    "verificar_ffmpeg",
]
