"""Contratos y tipos de datos desacoplados del motor de transcripción."""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

FORMATOS_SALIDA = ("txt", "srt", "vtt", "tsv", "json")
MODOS_PROGRESO = ("barra", "texto", "silencio")


@dataclass(frozen=True)
class OpcionesTranscripcion:
    """Parámetros de entrada para una tarea de transcripción."""

    idioma: str = "Spanish"
    modelo: str = "small"
    formato_salida: str = "txt"
    carpeta_salida: Path | None = None
    motor: str = "whisper"
    progreso: str = "barra"


@dataclass(frozen=True)
class ResultadoTranscripcion:
    """Resultado devuelto por cualquier motor de transcripción."""

    archivo_entrada: Path
    archivo_salida: Path
    motor: str
    modelo: str
    idioma: str


class MotorTranscripcion(Protocol):
    """Contrato común que debe implementar cada librería de transcripción."""

    nombre: str

    def transcribir(
        self,
        ruta_entrada: Path,
        carpeta_salida: Path,
        opciones: OpcionesTranscripcion,
    ) -> ResultadoTranscripcion:
        """Transcribe el archivo indicado y guarda la salida en carpeta_salida."""
        ...
