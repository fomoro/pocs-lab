"""Pruebas unitarias para el detector de páginas Smart y su flujo desacoplado."""

import csv
import tempfile
import unittest
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw
from pypdf import PdfReader

from dividir_smart import construir_parser
from pdf_por_hoja_smart.contratos import DeteccionPaginaSmart, OpcionesSmart
from pdf_por_hoja_smart.motores import crear_motor, listar_motores
from pdf_por_hoja_smart.motores.windows_ocr_smart import (
    aislar_pastilla_oscura,
    extraer_numero_libro,
)
from pdf_por_hoja_smart.servicio import dividir_smart_archivo


class DetectorFalso:
    """Detector doble de prueba para verificar desacoplamiento y nombres de salida."""

    nombre = "falso"

    def __init__(self, mapeo: dict[int, tuple[int | None, str, int]]) -> None:
        self.mapeo = mapeo

    def detectar_lote(
        self,
        imagenes_por_hoja: list[tuple[int, bytes]],
        opciones: OpcionesSmart,
    ) -> list[DeteccionPaginaSmart]:
        res: list[DeteccionPaginaSmart] = []
        for hoja_pdf, _ in imagenes_por_hoja:
            pag, lado, rot = self.mapeo[hoja_pdf]
            res.append(
                DeteccionPaginaSmart(
                    hoja_pdf=hoja_pdf,
                    pagina_libro=pag,
                    lado_detectado=lado,
                    rotacion_aplicada=rot,
                    texto_ocr=str(pag or ""),
                    metodo="simulado",
                )
            )
        return res


def _crear_pdf_con_imagenes(ruta: Path, paginas: list[tuple[int, int]]) -> None:
    """Crea un PDF multipágina cuyas hojas contienen imágenes PNG reales."""
    imgs = [Image.new("RGB", size, color=(250, 250, 250)) for size in paginas]
    imgs[0].save(ruta, format="PDF", save_all=True, append_images=imgs[1:])


class PruebasPdfPorHojaSmart(unittest.TestCase):
    def test_registro_motores(self) -> None:
        self.assertIn("windows_ocr", listar_motores())
        self.assertEqual(crear_motor("windows_ocr").nombre, "windows_ocr")
        with self.assertRaises(ValueError):
            crear_motor("desconocido")

    def test_extraer_numero_libro_izquierda_y_derecha(self) -> None:
        num_izq, _ = extraer_numero_libro("48 Unit 4", "izquierda")
        self.assertEqual(num_izq, 48)

        num_der, _ = extraer_numero_libro("That's entertainment! 161", "derecha")
        self.assertEqual(num_der, 161)

        num_der_inv, _ = extraer_numero_libro("159 That's entertainment!", "derecha")
        self.assertEqual(num_der_inv, 159)

        num_ejercicio, _ = extraer_numero_libro(
            "3. Have you ever had an accident? Unit 4 50", "izquierda"
        )
        self.assertEqual(num_ejercicio, 50)

        sin_num, _ = extraer_numero_libro("Unit 6 (VRB-76)", "izquierda")
        self.assertIsNone(sin_num)

    def test_aislar_pastilla_oscura_recorta_rectangulo_sin_texto_vecino(self) -> None:
        esquina = Image.new("RGB", (400, 120), color=(250, 250, 250))
        draw = ImageDraw.Draw(esquina)
        # Pastilla oscura a la izquierda con recuadro blanco interno simulando dígito
        draw.rectangle((10, 50, 130, 82), fill=(20, 20, 20))
        draw.rectangle((95, 58, 115, 74), fill=(245, 245, 245))
        # Texto vecino que no debe quedar unido a la pastilla
        draw.text((160, 60), "Unit 5", fill=(100, 100, 100))

        aislada = aislar_pastilla_oscura(esquina)
        self.assertIsNotNone(aislada)
        assert aislada is not None
        # Debe quedar compacta en ancho (solo la pastilla + padding, no hasta x=160*3)
        self.assertLess(aislada.width, 500)

    def test_nombra_por_numero_real_y_genera_indice_y_respaldo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            pdf = base / "SmartDemo.pdf"
            salida = base / "salida"
            # Hoja 2 horizontal para probar enderezado (rot=90 -> PDF rotate 270)
            _crear_pdf_con_imagenes(pdf, [(300, 400), (400, 300), (300, 400), (300, 400)])

            detector = DetectorFalso(
                {
                    1: (161, "derecha", 0),
                    2: (100, "izquierda", 90),
                    3: (None, "indeterminado", 0),
                    4: (100, "izquierda", 0),  # colisión intencional
                }
            )

            res = dividir_smart_archivo(
                pdf,
                OpcionesSmart(carpeta_salida=salida, progreso="silencio"),
                detector=detector,
            )

            self.assertEqual(res.total_paginas, 4)
            self.assertEqual(res.total_detectadas, 3)
            nombres = [h.archivo_salida.name for h in res.hojas]
            self.assertEqual(
                nombres,
                [
                    "161_SmartDemo.pdf",
                    "100_SmartDemo.pdf",
                    "sin_numero_hoja_03_SmartDemo.pdf",
                    "100_SmartDemo_dup2.pdf",
                ],
            )

            # Verificar que la hoja 2 quedó enderezada en retrato (ancho < alto)
            hoja2 = PdfReader(str(res.hojas[1].archivo_salida)).pages[0]
            self.assertLess(float(hoja2.mediabox.width), float(hoja2.mediabox.height))

            # Verificar indice.csv
            with res.archivo_indice.open("r", encoding="utf-8-sig") as fp:
                filas = list(csv.DictReader(fp))
            self.assertEqual(len(filas), 4)
            self.assertEqual(filas[0]["pagina_libro"], "161")
            self.assertEqual(filas[2]["pagina_libro"], "")

    def test_cli_valores_por_defecto(self) -> None:
        args = construir_parser().parse_args([])
        self.assertEqual(args.entrada, Path("entrada"))
        self.assertEqual(args.salida, Path("salida"))
        self.assertEqual(args.lado, "auto")
        self.assertFalse(args.sin_enderezar)
        self.assertFalse(args.estampar)
        self.assertEqual(args.motor, "windows_ocr")


if __name__ == "__main__":
    unittest.main()
