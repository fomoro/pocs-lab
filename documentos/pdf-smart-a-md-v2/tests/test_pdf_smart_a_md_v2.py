"""Suite de pruebas unitarias para el pipeline de 4 pasadas de pdf-smart-a-md-v2."""

import unittest

from pdf_smart_a_md_v2.contratos import (
    CasillaDetectada,
    GrillaCasillas,
    LineaOcr,
    ResultadoPasadasHoja,
)
from pdf_smart_a_md_v2.pasadas.pasada1_serie_paginas import (
    LecturaCrudaHoja,
    normalizar_digitos_pastilla,
    reconciliar_serie_pdf,
)
from pdf_smart_a_md_v2.pasadas.pasada4_ensamblador_md import ensamblar_markdown_hoja


def _lec(hoja: int, num: int | None, metodo: str = "pastilla_aislada", prelim: bool = False) -> LecturaCrudaHoja:
    return LecturaCrudaHoja(
        hoja_pdf=hoja,
        numero_crudo=num if num is not None else None,
        confianza=95 if num is not None else 0,
        metodo_crudo=metodo if num is not None else "sin_lectura",
        unidad_pie="Unit 3",
        lado_detectado="izquierda",
        rotacion_aplicada=0,
        pista_preliminar=prelim,
    )


class PruebasPasada1Serie(unittest.TestCase):
    """Verifica el doble umbral matemático (total N + consenso L) y casos borde."""

    def test_caso_negativo_dos_lecturas_en_20_hojas_no_infiere(self) -> None:
        lecturas = [
            _lec(1, 10),
            _lec(2, 11),
            *[_lec(h, None) for h in range(3, 21)],
        ]
        res = reconciliar_serie_pdf(lecturas)
        self.assertEqual(len(res), 20)
        self.assertEqual(res[0].pagina_libro, 10)
        self.assertEqual(res[0].metodo_numero, "dudoso_sin_consenso")
        self.assertEqual(res[1].pagina_libro, 11)
        self.assertEqual(res[1].metodo_numero, "dudoso_sin_consenso")
        for r in res[2:]:
            self.assertIsNone(r.pagina_libro)
            self.assertEqual(r.metodo_numero, "sin_lectura")

    def test_caso_negativo_bajo_consenso_entre_leidas_no_pisa(self) -> None:
        # N=10 -> min_inliers=5; 5 siguen 10..14 pero otras 4 son hojas sueltas -> 5/9 = 55.6% < 75%
        lecturas = [
            _lec(1, 10),
            _lec(2, 11),
            _lec(3, 12),
            _lec(4, 13),
            _lec(5, 14),
            _lec(6, 77),
            _lec(7, 92),
            _lec(8, 131),
            _lec(9, 158),
            _lec(10, None),
        ]
        res = reconciliar_serie_pdf(lecturas)
        self.assertEqual(res[5].pagina_libro, 77)
        self.assertEqual(res[5].metodo_numero, "dudoso_sin_consenso")
        self.assertIsNone(res[9].pagina_libro)

    def test_recupera_002_a_038_y_respeta_salto_de_hoja_omitida(self) -> None:
        # Simula haven't.pdf: H01..H16 pares 46..16 (con H05=2 falso y H10=None), H17..H22 pares 12..2
        esperados = [46, 44, 42, 40, 38, 36, 34, 32, 30, 28, 26, 24, 22, 20, 18, 16, 12, 10, 8, 6, 4, 2]
        lecturas: list[LecturaCrudaHoja] = []
        for idx, real in enumerate(esperados, start=1):
            if idx == 5:
                lecturas.append(_lec(idx, 2, metodo="tira_invertida"))
            elif idx == 10:
                lecturas.append(_lec(idx, None))
            else:
                lecturas.append(_lec(idx, real))

        res = reconciliar_serie_pdf(lecturas)
        obtenidos = [r.pagina_libro for r in res]
        self.assertEqual(obtenidos, esperados)
        self.assertEqual(res[4].numero_ocr_crudo, 2)
        self.assertEqual(res[4].pagina_libro, 38)
        self.assertEqual(res[4].metodo_numero, "serie_corregida")
        self.assertEqual(res[9].pagina_libro, 28)
        self.assertEqual(res[9].metodo_numero, "serie_inferida")
        self.assertEqual(res[16].pagina_libro, 12)

    def test_pdf_preliminar_asigna_pre_xx(self) -> None:
        lecturas = [_lec(h, None, prelim=(h == 1)) for h in range(1, 6)]
        res = reconciliar_serie_pdf(lecturas)
        self.assertEqual([r.identificador_preliminar for r in res], ["pre_01", "pre_02", "pre_03", "pre_04", "pre_05"])
        self.assertTrue(all(r.metodo_numero == "preliminar" for r in res))

    def test_normalizar_digitos_pastilla_repara_homografos(self) -> None:
        self.assertEqual(normalizar_digitos_pastilla("Page 3B"), 38)
        self.assertEqual(normalizar_digitos_pastilla("Page IO"), 10)
        self.assertEqual(normalizar_digitos_pastilla("26 Page"), 26)


class PruebasPasada4Ensamblador(unittest.TestCase):
    """Verifica tablas GFM con ☐, exclusión de marcas no impresas y listas pareadas."""

    def test_ensambla_grilla_9x3_y_preguntas_pareadas_1a3_frente_a_4a6(self) -> None:
        xs = (776, 1086, 1388)
        ys = (545, 585, 625, 725, 765, 805, 900, 940, 980)
        casillas = tuple(
            tuple(CasillaDetectada(x=xc, y=yf, tamano=30, marcada_impresa=False) for xc in xs)
            for yf in ys
        )
        grilla = GrillaCasillas(columnas_x=xs, filas_y=ys, casillas=casillas)
        lineas = (
            LineaOcr("Ellen", 778, 470, 56, 22),
            LineaOcr("Amber", 1077, 469, 80, 22),
            LineaOcr("Molly", 1390, 465, 65, 24),
            LineaOcr("Hudson Street apartment", 255, 506, 330, 30),
            *[LineaOcr(f"opinion {idx}", 288, yf + 2, 170, 26) for idx, yf in enumerate(ys, 1)],
            LineaOcr("1. How much is the rent?", 204, 1478, 330, 30),
            LineaOcr("2. How many bedrooms does it have?", 201, 1532, 480, 32),
            LineaOcr("3.", 200, 1592, 20, 23),
            LineaOcr("4.", 966, 1488, 20, 22),
            LineaOcr("5.", 965, 1542, 20, 22),
            LineaOcr("6.", 964, 1596, 20, 22),
        )
        datos = ResultadoPasadasHoja(
            hoja_pdf=5,
            pagina_libro=38,
            numero_ocr_crudo=38,
            identificador_preliminar="",
            unidad_pie="Unit 3",
            lado_detectado="izquierda",
            rotacion_aplicada=0,
            metodo_numero="pastilla_aislada",
            ancho_pagina=1595,
            alto_pagina=2262,
            grillas_casillas=(grilla,),
            lineas=lineas,
        )
        md = ensamblar_markdown_hoja(datos)
        self.assertIn("# Unit 3 · Page 38", md)
        self.assertEqual(md.count("☐"), 27)
        self.assertEqual(md.count("☒"), 0)
        self.assertIn("| 1. How much is the rent? | 4. |", md)
        self.assertIn("| 2. How many bedrooms does it have? | 5. |", md)
        self.assertIn("| 3. | 6. |", md)

    def test_markdown_directo_respeta_override(self) -> None:
        datos = ResultadoPasadasHoja(
            hoja_pdf=1,
            pagina_libro=10,
            numero_ocr_crudo=10,
            identificador_preliminar="",
            unidad_pie="Unit 1",
            lado_detectado="izquierda",
            rotacion_aplicada=0,
            metodo_numero="pastilla_aislada",
            ancho_pagina=1000,
            alto_pagina=1400,
            markdown_directo="# Unit 1 · Page 10\n\nCustom\n",
        )
        self.assertEqual(ensamblar_markdown_hoja(datos), "# Unit 1 · Page 10\n\nCustom\n")


if __name__ == "__main__":
    unittest.main()
