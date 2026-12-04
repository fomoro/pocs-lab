"""Pruebas unitarias para pdf-smart-a-md (estructura pdf/ + md/, columnas y filtros)."""

import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from convertir_smart import construir_parser
from pdf_smart_a_md.contratos import LineaOcr, OpcionesSmartMd, ResultadoOcrHoja
from pdf_smart_a_md.markdown_builder import construir_markdown_hoja
from pdf_smart_a_md.motores import crear_motor, listar_motores
from pdf_smart_a_md.motores.windows_ocr_md import (
    aislar_digitos_pastilla,
    limpiar_grafito_y_trasluz,
)
from pdf_smart_a_md.servicio import convertir_smart_archivo


class MotorSimulado:
    """Motor doble de prueba para validar estructura de carpetas y nombres cortos."""

    nombre = "simulado"

    def procesar_lote(
        self,
        imagenes_por_hoja: list[tuple[int, bytes]],
        opciones: OpcionesSmartMd,
    ) -> list[ResultadoOcrHoja]:
        return [
            ResultadoOcrHoja(
                hoja_pdf=1,
                pagina_libro=48,
                unidad_pie="Unit 4",
                lado_detectado="izquierda",
                rotacion_aplicada=0,
                metodo_numero="tira_invertida",
                ancho_pagina=1000,
                alto_pagina=1400,
                lineas=(
                    LineaOcr("Class 17", 100, 60, 220, 42),
                    LineaOcr("What's Cooking?", 100, 110, 520, 68),
                    LineaOcr("1 CULTURE (VRB-76)", 100, 210, 420, 34),
                    LineaOcr("Cooking is popular _lbV in North America.", 100, 270, 650, 26),
                    LineaOcr("48 Unit 4", 60, 1340, 220, 26),
                ),
            ),
            ResultadoOcrHoja(
                hoja_pdf=2,
                pagina_libro=None,
                unidad_pie="",
                lado_detectado="indeterminado",
                rotacion_aplicada=0,
                metodo_numero="sin_numero",
                ancho_pagina=1000,
                alto_pagina=1400,
                lineas=(LineaOcr("Appendix", 100, 80, 300, 48),),
            ),
        ]


def _crear_pdf_prueba(ruta: Path) -> None:
    imgs = [Image.new("RGB", (300, 400), color=(255, 255, 255)) for _ in range(2)]
    imgs[0].save(ruta, format="PDF", save_all=True, append_images=imgs[1:])


class PruebasPdfSmartAMd(unittest.TestCase):
    def test_registro_motores(self) -> None:
        self.assertIn("windows_ocr", listar_motores())
        self.assertEqual(crear_motor("windows_ocr").nombre, "windows_ocr")

    def test_estructura_carpetas_pdf_y_md_con_nombre_corto(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            pdf = base / "Class 17.pdf"
            salida = base / "salida"
            _crear_pdf_prueba(pdf)

            res = convertir_smart_archivo(
                pdf,
                OpcionesSmartMd(carpeta_salida=salida, progreso="silencio"),
                motor=MotorSimulado(),
            )

            self.assertTrue((salida / "Class 17" / "pdf" / "048.pdf").is_file())
            self.assertTrue((salida / "Class 17" / "md" / "048.md").is_file())
            self.assertTrue((salida / "Class 17" / "pdf" / "sin_numero_02.pdf").is_file())
            self.assertTrue((salida / "Class 17" / "md" / "sin_numero_02.md").is_file())
            self.assertTrue((salida / "Class 17" / "indice.csv").is_file())

            md_48 = (salida / "Class 17" / "md" / "048.md").read_text(encoding="utf-8")
            self.assertIn("# Página 48 · Unit 4", md_48)
            self.assertIn("## What's Cooking?", md_48)
            self.assertNotIn("_lbV", md_48)
            self.assertNotIn("VRB-76", md_48)

    def test_ordena_tres_columnas_sin_mezclar_renglones(self) -> None:
        lineas = [
            LineaOcr("THE REAL ART OF ACTING", 100, 120, 700, 46),
            # Columna 1 (x=100) y Columna 2 (x=420) intercaladas en Y
            LineaOcr("Col1 linea 1", 100, 220, 240, 24),
            LineaOcr("Col2 linea 1", 420, 222, 240, 24),
            LineaOcr("Col1 linea 2", 100, 255, 240, 24),
            LineaOcr("Col2 linea 2", 420, 257, 240, 24),
            LineaOcr("Col1 linea 3", 100, 290, 240, 24),
            LineaOcr("Col2 linea 3", 420, 292, 240, 24),
            LineaOcr("Col1 linea 4", 100, 325, 240, 24),
            LineaOcr("Col2 linea 4", 420, 327, 240, 24),
            LineaOcr("Col1 linea 5", 100, 360, 240, 24),
            LineaOcr("Col2 linea 5", 420, 362, 240, 24),
        ]
        ocr = ResultadoOcrHoja(
            hoja_pdf=2,
            pagina_libro=159,
            unidad_pie="That's entertainment!",
            lado_detectado="derecha",
            rotacion_aplicada=0,
            metodo_numero="tira_invertida",
            ancho_pagina=1000,
            alto_pagina=1400,
            lineas=tuple(lineas),
        )
        md = construir_markdown_hoja(ocr)
        self.assertLess(md.index("Col1 linea 4"), md.index("Col2 linea 1"))

    def test_filtro_grafito_blanquea_gris_tenue_y_conserva_color(self) -> None:
        img = Image.new("RGB", (20, 20), color=(255, 255, 255))
        img.putpixel((5, 5), (195, 198, 196))   # lápiz gris tenue -> blanco
        img.putpixel((10, 10), (30, 30, 30))     # texto negro -> intacto
        img.putpixel((15, 15), (235, 140, 40))   # subtítulo naranja -> intacto

        limpia = limpiar_grafito_y_trasluz(img)
        self.assertEqual(limpia.getpixel((5, 5)), (255, 255, 255))
        self.assertEqual(limpia.getpixel((10, 10)), (30, 30, 30))
        self.assertEqual(limpia.getpixel((15, 15)), (235, 140, 40))

    def test_aislar_digitos_pastilla_ignora_borde_inferior_escaner(self) -> None:
        esquina = Image.new("RGB", (500, 160), color=(250, 250, 250))
        draw = ImageDraw.Draw(esquina)
        # Pastilla real con dígitos blancos en x=130..165
        draw.rectangle((0, 90, 180, 118), fill=(25, 25, 25))
        draw.rectangle((135, 96, 162, 112), fill=(245, 245, 245))
        # Borde inferior moteado de escáner a todo lo ancho (y=145..159)
        draw.rectangle((0, 145, 499, 159), fill=(50, 50, 50))
        for x in range(10, 490, 8):
            esquina.putpixel((x, 150), (200, 200, 200))

        recorte = aislar_digitos_pastilla(esquina, lado="izquierda")
        self.assertIsNotNone(recorte)

    def test_cli_por_defecto(self) -> None:
        args = construir_parser().parse_args([])
        self.assertEqual(args.entrada, Path("entrada"))
        self.assertEqual(args.salida, Path("salida"))
        self.assertFalse(args.solo_md)


if __name__ == "__main__":
    unittest.main()
