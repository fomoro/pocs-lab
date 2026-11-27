"""Implementación del motor de transcripción local usando openai-whisper."""

from pathlib import Path

from transcripcion_obs.contratos import (
    FORMATOS_SALIDA,
    OpcionesTranscripcion,
    ResultadoTranscripcion,
)


class MotorWhisperLocal:
    """Adaptador para la librería openai-whisper ejecutada en local."""

    nombre = "whisper"

    def transcribir(
        self,
        ruta_entrada: Path,
        carpeta_salida: Path,
        opciones: OpcionesTranscripcion,
    ) -> ResultadoTranscripcion:
        """Transcribe un archivo de audio o video con openai-whisper."""
        if opciones.formato_salida not in FORMATOS_SALIDA:
            formatos = ", ".join(FORMATOS_SALIDA)
            raise ValueError(
                f"Formato no soportado: '{opciones.formato_salida}'. Usa uno de: {formatos}."
            )

        try:
            import torch
            import whisper
            from whisper.utils import get_writer
        except ImportError as exc:
            raise RuntimeError(
                "Falta instalar 'openai-whisper' (y 'torch') en el entorno Python activo."
            ) from exc

        usar_fp16 = bool(torch.cuda.is_available())
        modelo = whisper.load_model(opciones.modelo)
        resultado = modelo.transcribe(
            str(ruta_entrada),
            language=opciones.idioma,
            fp16=usar_fp16,
        )

        escritor = get_writer(opciones.formato_salida, str(carpeta_salida))
        escritor(resultado, str(ruta_entrada))

        archivo_salida = carpeta_salida / f"{ruta_entrada.stem}.{opciones.formato_salida}"
        return ResultadoTranscripcion(
            archivo_entrada=ruta_entrada,
            archivo_salida=archivo_salida,
            motor=self.nombre,
            modelo=opciones.modelo,
            idioma=opciones.idioma,
        )
