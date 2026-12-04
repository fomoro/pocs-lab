"""Interfaz de línea de comandos para dividir PDFs por hoja y numerarlos en local."""

import argparse
import sys
from pathlib import Path

from pdf_por_hoja import (
    MODOS_PROGRESO,
    POSICIONES_NUMERO,
    OpcionesDivision,
    dividir_ruta,
)
from pdf_por_hoja.motores import listar_motores


def construir_parser() -> argparse.ArgumentParser:
    """Construye el parser de argumentos para la CLI."""
    parser = argparse.ArgumentParser(
        description=(
            "Divide uno o varios archivos PDF en un PDF por hoja, "
            "estampando el número de página en cada archivo generado."
        )
    )
    parser.add_argument(
        "entrada",
        nargs="?",
        type=Path,
        default=Path("entrada"),
        help="Ruta a un archivo .pdf o a una carpeta con PDFs (por defecto: entrada).",
    )
    parser.add_argument(
        "--salida",
        type=Path,
        default=Path("salida"),
        help="Carpeta raíz destino donde se creará una subcarpeta por PDF (por defecto: salida).",
    )
    parser.add_argument(
        "--posicion",
        default="inferior-derecha",
        choices=POSICIONES_NUMERO,
        help="Posición del número dentro de cada hoja (por defecto: inferior-derecha).",
    )
    parser.add_argument(
        "--formato",
        default="Página {n} de {total}",
        help="Plantilla del número estampado usando {n} y {total} (por defecto: 'Página {n} de {total}').",
    )
    parser.add_argument(
        "--sin-numero",
        action="store_true",
        help="Divide las hojas sin estampar el número visible dentro de la página.",
    )
    parser.add_argument(
        "--motor",
        default="pypdf",
        choices=listar_motores(),
        help="Motor de procesamiento PDF a utilizar (por defecto: pypdf).",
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

    opciones = OpcionesDivision(
        carpeta_salida=args.salida,
        motor=args.motor,
        posicion=args.posicion,
        formato_etiqueta=args.formato,
        incluir_numero=not args.sin_numero,
        progreso=args.progreso,
    )

    try:
        lote = dividir_ruta(args.entrada, opciones)
    except (FileNotFoundError, RuntimeError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    for res in lote.resultados:
        print(
            f"Listo ({res.motor}): {res.archivo_entrada.name} -> "
            f"{res.total_paginas} hojas en {res.carpeta_salida}"
        )
    print(f"Total procesado: {lote.total_archivos} PDF(s), {lote.total_paginas} hojas.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
