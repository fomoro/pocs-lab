"""Motor orquestador del pipeline local de cuatro pasadas."""

from io import BytesIO
from pathlib import Path
import tempfile

import numpy as np
from PIL import Image

from pdf_smart_a_md_v2.contratos import (
    LADOS_VALIDOS,
    MODOS_PROGRESO,
    OpcionesSmartV2,
    ResultadoPasadasHoja,
)
from pdf_smart_a_md_v2.pasadas.pasada1_serie_paginas import ejecutar_pasada1_lote
from pdf_smart_a_md_v2.pasadas.pasada2_geometria_visual import ejecutar_pasada2_lote
from pdf_smart_a_md_v2.pasadas.pasada3_ocr_diferencial import ejecutar_pasada3_lote
from pdf_smart_a_md_v2.pasadas.pasada4_ensamblador_md import ensamblar_markdown_hoja


class MotorLocalMultipasada:
    """Ejecuta las cuatro pasadas locales sin requerir GPU ni API externa."""

    nombre = "local_multipasada"

    def procesar_lote(
        self,
        imagenes_por_hoja: list[tuple[int, bytes]],
        opciones: OpcionesSmartV2,
    ) -> list[ResultadoPasadasHoja]:
        if opciones.lado_esperado not in LADOS_VALIDOS:
            raise ValueError(f"Lado inválido: {opciones.lado_esperado}")
        if opciones.progreso not in MODOS_PROGRESO:
            raise ValueError(f"Modo de progreso inválido: {opciones.progreso}")
        if not imagenes_por_hoja:
            return []

        orden_hojas = [h for h, _ in imagenes_por_hoja]
        imagenes_crudas = {
            h: Image.open(BytesIO(raw)).convert("RGB")
            for h, raw in imagenes_por_hoja
        }

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp = Path(tmp_dir)

            # Pasada 1: Serie y numeración auditada del PDF
            numeraciones, enderezadas = ejecutar_pasada1_lote(
                imagenes_crudas=imagenes_crudas,
                orden_hojas=orden_hojas,
                lado_esperado=opciones.lado_esperado,
                enderezar_hojas=opciones.enderezar_hojas,
                tmp=tmp,
            )

            # Pasada 2: Geometría visual (insignias, cintas, cajas y grillas ☐)
            zonas_map, grillas_map, sin_pildoras = ejecutar_pasada2_lote(
                imagenes_enderezadas=enderezadas,
                orden_hojas=orden_hojas,
                tmp=tmp,
            )

            # Pasada 3: OCR diferencial nítido 1.5x Lanczos sin blanqueo destructivo
            lineas_map = ejecutar_pasada3_lote(
                imagenes_sin_pildoras=sin_pildoras,
                orden_hojas=orden_hojas,
                tmp=tmp,
            )

            # Pasada 4: Ensamblado GFM con apoyo de imagen gris para chulos impresos en bancos
            resultados: list[ResultadoPasadasHoja] = []
            for rec in numeraciones:
                h = rec.hoja_pdf
                im_end = enderezadas[h]
                gris_pag = np.array(im_end.convert("L"))
                parcial = ResultadoPasadasHoja(
                    hoja_pdf=h,
                    pagina_libro=rec.pagina_libro,
                    numero_ocr_crudo=rec.numero_ocr_crudo,
                    identificador_preliminar=rec.identificador_preliminar,
                    unidad_pie=rec.unidad_pie,
                    lado_detectado=rec.lado_detectado,
                    rotacion_aplicada=rec.rotacion_aplicada,
                    metodo_numero=rec.metodo_numero,
                    ancho_pagina=im_end.width,
                    alto_pagina=im_end.height,
                    zonas_visuales=zonas_map.get(h, ()),
                    grillas_casillas=grillas_map.get(h, ()),
                    lineas=lineas_map.get(h, ()),
                )
                md = ensamblar_markdown_hoja(parcial, gris_pagina=gris_pag)
                resultados.append(
                    ResultadoPasadasHoja(
                        hoja_pdf=parcial.hoja_pdf,
                        pagina_libro=parcial.pagina_libro,
                        numero_ocr_crudo=parcial.numero_ocr_crudo,
                        identificador_preliminar=parcial.identificador_preliminar,
                        unidad_pie=parcial.unidad_pie,
                        lado_detectado=parcial.lado_detectado,
                        rotacion_aplicada=parcial.rotacion_aplicada,
                        metodo_numero=parcial.metodo_numero,
                        ancho_pagina=parcial.ancho_pagina,
                        alto_pagina=parcial.alto_pagina,
                        zonas_visuales=parcial.zonas_visuales,
                        grillas_casillas=parcial.grillas_casillas,
                        lineas=parcial.lineas,
                        markdown_directo=md,
                    )
                )
            return resultados
