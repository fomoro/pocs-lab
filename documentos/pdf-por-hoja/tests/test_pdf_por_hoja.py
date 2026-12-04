"""Pruebas unitarias para el flujo desacoplado de división de PDF por hoja."""

import tempfile
import unittest
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas

from dividir import construir_parser
from pdf_por_hoja.contratos import OpcionesDivision, ResultadoArchivoPdf
from pdf_por_hoja.motores import crear_motor, listar_motores
from pdf_por_hoja.servicio import dividir_archivo, dividir_ruta, resolver_pdfs_entrada


def _crear_pdf_prueba(ruta: Path, textos: list[str], rotar_primera: int = 0) -> None:
    """Genera un PDF multipágina real para pruebas locales."""
    c = canvas.Canvas(str(ruta), pagesize=(400, 600))
    for texto in textos:
        c.drawString(50, 500, texto)
        c.showPage()
    c.save()

    if rotar_primera:
        lector = PdfReader(str(ruta))
        escritor = PdfWriter()
        for i, pagina in enumerate(lector.pages):
            if i == 0:
                pagina.rotate(rotar_primera)
            escritor.add_page(pagina)
        with ruta.open("wb") as fp:
            escritor.write(fp)


class MotorFalso:
    """Motor doble de prueba para verificar el desacoplamiento."""

    nombre = "falso"

    def __init__(self) -> None:
        self.llamadas: list[tuple[Path, Path, OpcionesDivision]] = []

    def dividir(
        self,
        ruta_entrada: Path,
        carpeta_destino: Path,
        opciones: OpcionesDivision,
    ) -> ResultadoArchivoPdf:
        self.llamadas.append((ruta_entrada, carpeta_destino, opciones))
        carpeta_destino.mkdir(parents=True, exist_ok=True)
        hoja = carpeta_destino / f"{ruta_entrada.stem}_hoja_01.pdf"
        hoja.write_bytes(b"%PDF-1.4\n")
        return ResultadoArchivoPdf(
            archivo_entrada=ruta_entrada,
            carpeta_salida=carpeta_destino,
            archivos_generados=(hoja,),
            total_paginas=1,
            motor=self.nombre,
        )


class PruebasPdfPorHoja(unittest.TestCase):
    def test_registro_motores_incluye_pypdf_y_rechaza_desconocido(self) -> None:
        self.assertIn("pypdf", listar_motores())
        self.assertEqual(crear_motor("pypdf").nombre, "pypdf")
        with self.assertRaises(ValueError):
            crear_motor("inexistente")

    def test_validaciones_de_entrada(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            with self.assertRaises(FileNotFoundError):
                resolver_pdfs_entrada(base / "no_existe.pdf")

            no_pdf = base / "notas.txt"
            no_pdf.write_text("hola", encoding="utf-8")
            with self.assertRaises(ValueError):
                resolver_pdfs_entrada(no_pdf)

            carpeta_vacia = base / "vacia"
            carpeta_vacia.mkdir()
            with self.assertRaises(ValueError):
                resolver_pdfs_entrada(carpeta_vacia)

    def test_delega_en_motor_con_subcarpeta_por_pdf(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            pdf = base / "Class 17.pdf"
            pdf.write_bytes(b"%PDF-1.4\n")
            salida = base / "salida"
            motor = MotorFalso()

            res = dividir_archivo(
                pdf,
                OpcionesDivision(carpeta_salida=salida),
                motor=motor,
            )

            self.assertEqual(res.motor, "falso")
            self.assertEqual(res.carpeta_salida, (salida / "Class 17").resolve())
            self.assertEqual(len(motor.llamadas), 1)

    def test_divide_y_estampa_numero_de_pagina_en_cada_hoja(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            pdf = base / "Guia.pdf"
            salida = base / "salida"
            _crear_pdf_prueba(pdf, ["Contenido A", "Contenido B", "Contenido C"])

            res = dividir_archivo(
                pdf,
                OpcionesDivision(
                    carpeta_salida=salida,
                    progreso="silencio",
                ),
            )

            self.assertEqual(res.total_paginas, 3)
            self.assertEqual(
                [p.name for p in res.archivos_generados],
                ["Guia_hoja_01.pdf", "Guia_hoja_02.pdf", "Guia_hoja_03.pdf"],
            )

            for i, ruta_hoja in enumerate(res.archivos_generados, start=1):
                lector = PdfReader(str(ruta_hoja))
                self.assertEqual(len(lector.pages), 1)
                texto = lector.pages[0].extract_text() or ""
                self.assertIn(f"Página {i} de 3", texto)

    def test_divide_pagina_rotada_y_soporta_sin_numero(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            pdf = base / "Rotado.pdf"
            salida = base / "salida"
            _crear_pdf_prueba(pdf, ["Hoja uno", "Hoja dos"], rotar_primera=90)

            res = dividir_archivo(
                pdf,
                OpcionesDivision(
                    carpeta_salida=salida,
                    formato_etiqueta="Hoja {n}",
                    progreso="silencio",
                ),
            )
            primera = PdfReader(str(res.archivos_generados[0]))
            self.assertEqual((primera.pages[0].rotation or 0) % 360, 0)
            self.assertIn("Hoja 1", primera.pages[0].extract_text() or "")

            salida_sin = base / "salida_sin"
            res_sin = dividir_archivo(
                pdf,
                OpcionesDivision(
                    carpeta_salida=salida_sin,
                    incluir_numero=False,
                    progreso="silencio",
                ),
            )
            texto_sin = PdfReader(str(res_sin.archivos_generados[0])).pages[0].extract_text() or ""
            self.assertNotIn("Hoja 1", texto_sin)

    def test_procesa_lote_en_carpeta_sin_mezclar_salidas(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            entrada = base / "entrada"
            salida = base / "salida"
            entrada.mkdir()
            _crear_pdf_prueba(entrada / "A.pdf", ["A1", "A2"])
            _crear_pdf_prueba(entrada / "B.pdf", ["B1"])

            lote = dividir_ruta(
                entrada,
                OpcionesDivision(carpeta_salida=salida, progreso="silencio"),
            )

            self.assertEqual(lote.total_archivos, 2)
            self.assertEqual(lote.total_paginas, 3)
            self.assertTrue((salida / "A" / "A_hoja_02.pdf").is_file())
            self.assertTrue((salida / "B" / "B_hoja_01.pdf").is_file())

    def test_cli_valores_por_defecto(self) -> None:
        args = construir_parser().parse_args([])
        self.assertEqual(args.entrada, Path("entrada"))
        self.assertEqual(args.salida, Path("salida"))
        self.assertEqual(args.posicion, "inferior-derecha")
        self.assertEqual(args.formato, "Página {n} de {total}")
        self.assertFalse(args.sin_numero)
        self.assertEqual(args.motor, "pypdf")
        self.assertEqual(args.progreso, "barra")


if __name__ == "__main__":
    unittest.main()
