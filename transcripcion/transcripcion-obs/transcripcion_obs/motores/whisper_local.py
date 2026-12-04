"""Implementación del motor de transcripción local usando openai-whisper."""

from pathlib import Path

from transcripcion_obs.contratos import (
    FORMATOS_SALIDA,
    MODOS_PROGRESO,
    OpcionesTranscripcion,
    ResultadoTranscripcion,
)

MAPA_VERBOSE: dict[str, bool | None] = {
    "barra": False,
    "texto": True,
    "silencio": None,
}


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
        if opciones.progreso not in MAPA_VERBOSE:
            modos = ", ".join(MODOS_PROGRESO)
            raise ValueError(
                f"Modo de progreso no soportado: '{opciones.progreso}'. Usa uno de: {modos}."
            )

        mostrar_estado = opciones.progreso != "silencio"
        if mostrar_estado:
            print(f"Inicializando motor '{self.nombre}' ({opciones.modelo})...", flush=True)

        try:
            import torch
            import whisper
            from whisper.utils import get_writer
        except ImportError as exc:
            raise RuntimeError(
                "Falta instalar 'openai-whisper' (y 'torch') en el entorno Python activo."
            ) from exc

        usar_fp16 = bool(torch.cuda.is_available())
        if mostrar_estado:
            dispositivo = "GPU CUDA" if usar_fp16 else "CPU"
            print(f"Cargando modelo '{opciones.modelo}' en {dispositivo}...", flush=True)

        modelo = whisper.load_model(opciones.modelo)
        if mostrar_estado:
            print(f"Transcribiendo '{ruta_entrada.name}'...", flush=True)

        resultado = modelo.transcribe(
            str(ruta_entrada),
            language=opciones.idioma,
            fp16=usar_fp16,
            verbose=MAPA_VERBOSE[opciones.progreso],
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
