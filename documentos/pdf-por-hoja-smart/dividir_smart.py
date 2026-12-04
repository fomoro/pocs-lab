"""Interfaz de línea de comandos para dividir PDFs de Smart usando su número impreso."""

import argparse
import sys
from pathlib import Path

from pdf_por_hoja_smart import (
    LADOS_VALIDOS,
    MODOS_PROGRESO,
    OpcionesSmart,
    dividir_smart_ruta,
)
from pdf_por_hoja_smart.motores import listar_motores


def construir_parser() -> argparse.ArgumentParser:
    """Construye el parser de argumentos para la CLI."""
    parser = argparse.ArgumentParser(
        description=(
            "Divide PDFs escaneados del libro Smart por hoja, detecta el número "
            "real de página abajo (izquierda o derecha) y nombra cada PDF con ese número."
        )
    )
    parser.add_argument(
        "entrada",
        nargs="?",
        type=Path,
        default=Path("entrada"),
        help="Ruta a un archivo .pdf o carpeta con PDFs (por defecto: entrada).",
    )
    parser.add_argument(
        "--salida",
        type=Path,
        default=Path("salida"),
        help="Carpeta raíz destino donde se creará una subcarpeta por PDF (por defecto: salida).",
    )
    parser.add_argument(
        "--lado",
        default="auto",
        choices=LADOS_VALIDOS,
        help="Esquina donde buscar el número: auto, izquierda o derecha (por defecto: auto).",
    )
    parser.add_argument(
        "--sin-enderezar",
        action="store_true",
        help="No enderezar hojas que vengan escaneadas en horizontal.",
    )
    parser.add_argument(
        "--estampar",
        action="store_true",
        help="Además de nombrar el archivo, estampa una etiqueta 'Pág. N' en la parte superior.",
    )
    parser.add_argument(
        "--motor",
        default="windows_ocr",
        choices=listar_motores(),
        help="Motor de detección OCR a utilizar (por defecto: windows_ocr).",
    )
    parser.add_argument(
        "--progreso",
        default="barra",
        choices=MODOS_PROGRESO,
        help="Cómo mostrar el avance: barra, texto o silencio (por defecto: barra).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Punto de entrada de la CLI."""
    parser = construir_parser()
    args = parser.parse_args(argv)

    opciones = OpcionesSmart(
        carpeta_salida=args.salida,
        motor=args.motor,
        lado_esperado=args.lado,
        enderezar_hojas=not args.sin_enderezar,
        estampar_etiqueta=args.estampar,
        progreso=args.progreso,
    )

    try:
        lote = dividir_smart_ruta(args.entrada, opciones)
    except (FileNotFoundError, RuntimeError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    for res in lote.resultados:
        print(
            f"Listo ({res.motor}): {res.archivo_entrada.name} -> "
            f"{res.total_detectadas}/{res.total_paginas} con número en {res.carpeta_salida}"
        )
    print(
        f"Total: {lote.total_archivos} PDF(s), "
        f"{lote.total_detectadas}/{lote.total_paginas} hojas numeradas."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
