"""CLI para extraer hojas numeradas en pdf/NNN.pdf y md/NNN.md con el pipeline de 4 pasadas."""

import argparse
from pathlib import Path
import sys

from pdf_smart_a_md_v2 import (
    LADOS_VALIDOS,
    MODOS_PROGRESO,
    OpcionesSmartV2,
    convertir_smart_ruta,
    listar_motores,
)


def construir_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Ejecuta el pipeline multi-pasada local (Serie + Geometría + OCR diferencial + GFM) "
            "sobre libros Smart escaneados, generando salida/<Libro>/pdf/NNN.pdf y md/NNN.md."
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
        help="Carpeta raíz destino (por defecto: salida).",
    )
    parser.add_argument(
        "--lado",
        default="auto",
        choices=LADOS_VALIDOS,
        help="Esquina donde buscar el número: auto, izquierda o derecha.",
    )
    parser.add_argument(
        "--sin-enderezar",
        action="store_true",
        help="No enderezar hojas que vengan escaneadas de lado.",
    )
    parser.add_argument(
        "--solo-md",
        action="store_true",
        help="Generar únicamente md/NNN.md e indice.csv sin exportar pdf/NNN.pdf.",
    )
    parser.add_argument(
        "--motor",
        default="local_multipasada",
        choices=listar_motores(),
        help="Motor de extracción multi-pasada (por defecto: local_multipasada).",
    )
    parser.add_argument(
        "--progreso",
        default="barra",
        choices=MODOS_PROGRESO,
        help="Modo de avance: barra, texto o silencio.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = construir_parser()
    args = parser.parse_args(argv)

    opciones = OpcionesSmartV2(
        carpeta_salida=args.salida,
        motor=args.motor,
        lado_esperado=args.lado,
        enderezar_hojas=not args.sin_enderezar,
        guardar_pdf=not args.solo_md,
        progreso=args.progreso,
    )

    try:
        lote = convertir_smart_ruta(args.entrada, opciones)
    except (FileNotFoundError, RuntimeError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    for res in lote.resultados:
        print(
            f"Listo ({res.motor}): {res.archivo_entrada.name} -> "
            f"cobertura={res.paginas_con_numero}/{res.total_paginas} "
            f"({res.cobertura_numeracion:.1f}%) en {res.carpeta_salida}"
        )
    print(
        f"Total global: {lote.total_archivos} PDF(s), "
        f"cobertura de numeración={lote.paginas_con_numero}/{lote.total_paginas} "
        f"({lote.cobertura_numeracion:.1f}%)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
