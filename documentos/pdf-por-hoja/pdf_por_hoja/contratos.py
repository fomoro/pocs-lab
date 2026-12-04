"""Contratos y tipos de datos desacoplados del motor de división de PDF."""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

POSICIONES_NUMERO = (
    "inferior-derecha",
    "inferior-centro",
    "inferior-izquierda",
    "superior-derecha",
    "superior-izquierda",
)
MODOS_PROGRESO = ("barra", "texto", "silencio")


@dataclass(frozen=True)
class OpcionesDivision:
    """Parámetros de entrada para dividir y numerar archivos PDF."""

    carpeta_salida: Path | None = None
    motor: str = "pypdf"
    posicion: str = "inferior-derecha"
    formato_etiqueta: str = "Página {n} de {total}"
    incluir_numero: bool = True
    progreso: str = "barra"


@dataclass(frozen=True)
class ResultadoArchivoPdf:
    """Resultado de dividir un archivo PDF en páginas individuales."""

    archivo_entrada: Path
    carpeta_salida: Path
    archivos_generados: tuple[Path, ...]
    total_paginas: int
    motor: str


@dataclass(frozen=True)
class ResultadoLotePdf:
    """Resultado consolidado al procesar uno o varios archivos PDF."""

    resultados: tuple[ResultadoArchivoPdf, ...]

    @property
    def total_archivos(self) -> int:
        return len(self.resultados)

    @property
    def total_paginas(self) -> int:
        return sum(r.total_paginas for r in self.resultados)


class MotorDivisionPdf(Protocol):
    """Contrato común que debe implementar cada librería de procesamiento PDF."""

    nombre: str

    def dividir(
        self,
        ruta_entrada: Path,
        carpeta_destino: Path,
        opciones: OpcionesDivision,
    ) -> ResultadoArchivoPdf:
        """Divide el PDF indicado en un archivo por hoja dentro de carpeta_destino."""
        ...
