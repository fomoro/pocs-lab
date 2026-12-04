"""Interfaz de línea de comandos para transcribir videos de OBS en local."""

import argparse
import sys
from pathlib import Path

from transcripcion_obs import (
    FORMATOS_SALIDA,
    OpcionesTranscripcion,
    transcribir_archivo,
)
from transcripcion_obs.contratos import MODOS_PROGRESO
from transcripcion_obs.motores import listar_motores


def construir_parser() -> argparse.ArgumentParser:
    """Construye el parser de argumentos para la CLI."""
    parser = argparse.ArgumentParser(
        description="Transcribe grabaciones locales de OBS a texto sin subir archivos a la nube."
    )
    parser.add_argument(
        "entrada",
        type=Path,
        help="Ruta al archivo de video o audio (por ejemplo, .mkv o .mp4).",
    )
    parser.add_argument(
        "--modelo",
        default="small",
        help="Tamaño del modelo del motor activo (por defecto: small; usa medium para mayor precisión).",
    )
    parser.add_argument(
        "--idioma",
        default="Spanish",
        help="Idioma del audio para evitar autodetección (por defecto: Spanish).",
    )
    parser.add_argument(
        "--formato",
        default="txt",
        choices=FORMATOS_SALIDA,
        help="Formato del archivo generado (por defecto: txt).",
    )
    parser.add_argument(
        "--salida",
        type=Path,
        default=None,
        help="Carpeta destino opcional. Si se omite, guarda junto al video original.",
    )
    parser.add_argument(
        "--motor",
        default="whisper",
        choices=listar_motores(),
        help="Motor de transcripción a utilizar (por defecto: whisper).",
    )
    parser.add_argument(
        "--progreso",
        default="barra",
        choices=MODOS_PROGRESO,
        help="Cómo mostrar el avance: barra (barra de porcentaje), texto (frases en vivo) o silencio.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Punto de entrada de la CLI."""
    parser = construir_parser()
    args = parser.parse_args(argv)

    opciones = OpcionesTranscripcion(
        idioma=args.idioma,
        modelo=args.modelo,
        formato_salida=args.formato,
        carpeta_salida=args.salida,
        motor=args.motor,
        progreso=args.progreso,
    )

    try:
        resultado = transcribir_archivo(args.entrada, opciones)
    except (FileNotFoundError, RuntimeError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(f"Transcripción lista ({resultado.motor}/{resultado.modelo}): {resultado.archivo_salida}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
