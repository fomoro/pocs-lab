"""Contratos y DTOs desacoplados para convertir libros Smart de PDF a PDF + Markdown."""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

LADOS_VALIDOS = ("auto", "izquierda", "derecha")
MODOS_PROGRESO = ("barra", "texto", "silencio")


@dataclass(frozen=True)
class LineaOcr:
    """Línea reconocida en la página con su caja delimitadora en píxeles."""

    texto: str
    x: float
    y: float
    ancho: float
    alto: float


@dataclass(frozen=True)
class OpcionesSmartMd:
    """Parámetros de ejecución para dividir y extraer Markdown de libros Smart."""

    carpeta_salida: Path | None = None
    motor: str = "windows_ocr"
    lado_esperado: str = "auto"
    enderezar_hojas: bool = True
    guardar_pdf: bool = True
    limpiar_grafito: bool = True
    progreso: str = "barra"


@dataclass(frozen=True)
class ResultadoOcrHoja:
    """Resultado completo de OCR y numeración sobre una hoja individual."""

    hoja_pdf: int
    pagina_libro: int | None
    unidad_pie: str
    lado_detectado: str
    rotacion_aplicada: int
    metodo_numero: str
    ancho_pagina: int
    alto_pagina: int
    lineas: tuple[LineaOcr, ...]


@dataclass(frozen=True)
class ResultadoHojaSmartMd:
    """Archivos exportados para una hoja procesada."""

    ocr: ResultadoOcrHoja
    archivo_pdf: Path | None
    archivo_md: Path


@dataclass(frozen=True)
class ResultadoArchivoSmartMd:
    """Resultado consolidado de procesar un PDF completo."""

    archivo_entrada: Path
    carpeta_salida: Path
    carpeta_pdf: Path
    carpeta_md: Path
    hojas: tuple[ResultadoHojaSmartMd, ...]
    archivo_indice: Path
    motor: str

    @property
    def total_paginas(self) -> int:
        return len(self.hojas)

    @property
    def total_numeradas(self) -> int:
        return sum(1 for h in self.hojas if h.ocr.pagina_libro is not None)


@dataclass(frozen=True)
class ResultadoLoteSmartMd:
    """Resultado consolidado de procesar uno o varios archivos PDF."""

    resultados: tuple[ResultadoArchivoSmartMd, ...]

    @property
    def total_archivos(self) -> int:
        return len(self.resultados)

    @property
    def total_paginas(self) -> int:
        return sum(r.total_paginas for r in self.resultados)

    @property
    def total_numeradas(self) -> int:
        return sum(r.total_numeradas for r in self.resultados)


class MotorSmartMd(Protocol):
    """Contrato común para motores de lectura OCR de libros Smart."""

    nombre: str

    def procesar_lote(
        self,
        imagenes_por_hoja: list[tuple[int, bytes]],
        opciones: OpcionesSmartMd,
    ) -> list[ResultadoOcrHoja]:
        """Detecta número de página, orientación y líneas con coordenadas por hoja."""
        ...
