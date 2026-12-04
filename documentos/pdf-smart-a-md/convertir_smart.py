"""CLI para extraer hojas numeradas en pdf/NNN.pdf y md/NNN.md desde libros Smart."""

import argparse
import sys
from pathlib import Path

from pdf_smart_a_md import (
    LADOS_VALIDOS,
    MODOS_PROGRESO,
    OpcionesSmartMd,
    convertir_smart_ruta,
)
from pdf_smart_a_md.motores import listar_motores


def construir_parser() -> argparse.ArgumentParser:
    """Construye el parser de línea de comandos."""
    parser = argparse.ArgumentParser(
        description=(
            "Divide libros Smart en PDF por hoja y extrae su texto impreso limpio en "
            "Markdown, creando salida/<Libro>/pdf/NNN.pdf y salida/<Libro>/md/NNN.md."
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
        help="Esquina donde buscar el número: auto, izquierda o derecha (por defecto: auto).",
    )
    parser.add_argument(
        "--sin-enderezar",
        action="store_true",
        help="No enderezar hojas que vengan escaneadas de lado.",
    )
    parser.add_argument(
        "--solo-md",
        action="store_true",
        help="Generar únicamente los archivos .md e indice.csv sin exportar pdf/NNN.pdf.",
    )
    parser.add_argument(
        "--sin-filtro-grafito",
        action="store_true",
        help="Desactivar el blanqueo previo de trazos grises de lápiz y trasluz.",
    )
    parser.add_argument(
        "--motor",
        default="windows_ocr",
        choices=listar_motores(),
        help="Motor OCR a utilizar (por defecto: windows_ocr).",
    )
    parser.add_argument(
        "--progreso",
        default="barra",
        choices=MODOS_PROGRESO,
        help="Modo de avance: barra, texto o silencio (por defecto: barra).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """Punto de entrada principal."""
    parser = construir_parser()
    args = parser.parse_args(argv)

    opciones = OpcionesSmartMd(
        carpeta_salida=args.salida,
        motor=args.motor,
        lado_esperado=args.lado,
        enderezar_hojas=not args.sin_enderezar,
        guardar_pdf=not args.solo_md,
        limpiar_grafito=not args.sin_filtro_grafito,
        progreso=args.progreso,
    )

    try:
        lote = convertir_smart_ruta(args.entrada, opciones)
    except (FileNotFoundError, RuntimeError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    for res in lote.resultados:
        pct = (res.total_numeradas / res.total_paginas) * 100.0
        print(
            f"Listo ({res.motor}): {res.archivo_entrada.name} -> "
            f"{res.total_numeradas}/{res.total_paginas} ({pct:.1f}%) en {res.carpeta_salida}"
        )
    pct_total = (lote.total_numeradas / lote.total_paginas) * 100.0
    print(
        f"Total global: {lote.total_archivos} PDF(s), "
        f"{lote.total_numeradas}/{lote.total_paginas} ({pct_total:.1f}%) hojas numeradas."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
