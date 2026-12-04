"""Contratos y tipos de datos desacoplados para libros Smart en PDF."""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

LADOS_VALIDOS = ("auto", "izquierda", "derecha")
MODOS_PROGRESO = ("barra", "texto", "silencio")


@dataclass(frozen=True)
class OpcionesSmart:
    """Parámetros de entrada para dividir PDFs detectando su número de libro."""

    carpeta_salida: Path | None = None
    motor: str = "windows_ocr"
    lado_esperado: str = "auto"
    enderezar_hojas: bool = True
    estampar_etiqueta: bool = False
    progreso: str = "barra"


@dataclass(frozen=True)
class DeteccionPaginaSmart:
    """Resultado de detección del número impreso en una hoja del libro."""

    hoja_pdf: int
    pagina_libro: int | None
    lado_detectado: str
    rotacion_aplicada: int
    texto_ocr: str
    metodo: str


@dataclass(frozen=True)
class ResultadoHojaSmart:
    """Información de una hoja individual exportada."""

    deteccion: DeteccionPaginaSmart
    archivo_salida: Path


@dataclass(frozen=True)
class ResultadoArchivoSmart:
    """Resultado completo de procesar un archivo PDF de Smart."""

    archivo_entrada: Path
    carpeta_salida: Path
    hojas: tuple[ResultadoHojaSmart, ...]
    archivo_indice: Path
    motor: str

    @property
    def total_paginas(self) -> int:
        return len(self.hojas)

    @property
    def total_detectadas(self) -> int:
        return sum(1 for h in self.hojas if h.deteccion.pagina_libro is not None)


@dataclass(frozen=True)
class ResultadoLoteSmart:
    """Resultado consolidado al procesar uno o varios PDFs."""

    resultados: tuple[ResultadoArchivoSmart, ...]

    @property
    def total_archivos(self) -> int:
        return len(self.resultados)

    @property
    def total_paginas(self) -> int:
        return sum(r.total_paginas for r in self.resultados)

    @property
    def total_detectadas(self) -> int:
        return sum(r.total_detectadas for r in self.resultados)


class DetectorNumeroSmart(Protocol):
    """Contrato común para detectores de número de página en libros Smart."""

    nombre: str

    def detectar_lote(
        self,
        imagenes_por_hoja: list[tuple[int, bytes]],
        opciones: OpcionesSmart,
    ) -> list[DeteccionPaginaSmart]:
        """Detecta número de libro, lado y rotación para cada hoja de un PDF."""
        ...
