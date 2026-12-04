"""Contratos y DTOs inmutables para el pipeline multi-pasada pdf-smart-a-md-v2."""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

LADOS_VALIDOS = ("auto", "izquierda", "derecha")
MODOS_PROGRESO = ("barra", "texto", "silencio")
METODOS_NUMERO = (
    "tira_invertida",
    "pastilla_aislada",
    "serie_inferida",
    "serie_corregida",
    "preliminar",
    "dudoso_sin_consenso",
    "sin_lectura",
)


@dataclass(frozen=True)
class LineaOcr:
    """Línea reconocida en coordenadas de la página original enderezada."""

    texto: str
    x: float
    y: float
    ancho: float
    alto: float


@dataclass(frozen=True)
class ZonaVisual:
    """Componente cromático o estructural detectado en la Pasada 2."""

    tipo: str
    x: int
    y: int
    ancho: int
    alto: int
    etiqueta: str = ""


@dataclass(frozen=True)
class CasillaDetectada:
    """Casilla cuadrada detectada y si trae marca impresa de fábrica (ADR-02)."""

    x: int
    y: int
    tamano: int
    marcada_impresa: bool = False


@dataclass(frozen=True)
class GrillaCasillas:
    """Matriz regular de casillas cuadradas alineadas en filas y columnas."""

    columnas_x: tuple[int, ...]
    filas_y: tuple[int, ...]
    casillas: tuple[tuple[CasillaDetectada, ...], ...]

    @property
    def total_casillas(self) -> int:
        return sum(len(fila) for fila in self.casillas)


@dataclass(frozen=True)
class OpcionesSmartV2:
    """Parámetros de ejecución para el pipeline de cuatro pasadas."""

    carpeta_salida: Path | None = None
    motor: str = "local_multipasada"
    lado_esperado: str = "auto"
    enderezar_hojas: bool = True
    guardar_pdf: bool = True
    progreso: str = "barra"


@dataclass(frozen=True)
class ResultadoPasadasHoja:
    """Estado consolidado de una hoja tras las pasadas geométricas y de OCR."""

    hoja_pdf: int
    pagina_libro: int | None
    numero_ocr_crudo: int | None
    identificador_preliminar: str
    unidad_pie: str
    lado_detectado: str
    rotacion_aplicada: int
    metodo_numero: str
    ancho_pagina: int
    alto_pagina: int
    zonas_visuales: tuple[ZonaVisual, ...] = ()
    grillas_casillas: tuple[GrillaCasillas, ...] = ()
    lineas: tuple[LineaOcr, ...] = ()
    markdown_directo: str | None = None


@dataclass(frozen=True)
class ResultadoHojaSmartV2:
    """Archivos exportados para una hoja procesada."""

    datos: ResultadoPasadasHoja
    identificador_archivo: str
    archivo_pdf: Path | None
    archivo_md: Path


@dataclass(frozen=True)
class ResultadoArchivoSmartV2:
    """Resultado consolidado de procesar un PDF completo (mide cobertura, no exactitud)."""

    archivo_entrada: Path
    carpeta_salida: Path
    carpeta_pdf: Path
    carpeta_md: Path
    hojas: tuple[ResultadoHojaSmartV2, ...]
    archivo_indice: Path
    motor: str

    @property
    def total_paginas(self) -> int:
        return len(self.hojas)

    @property
    def paginas_con_numero(self) -> int:
        """Cobertura de páginas con número arábigo asignado."""
        return sum(1 for h in self.hojas if h.datos.pagina_libro is not None)

    @property
    def cobertura_numeracion(self) -> float:
        if not self.hojas:
            return 0.0
        return (self.paginas_con_numero / len(self.hojas)) * 100.0


@dataclass(frozen=True)
class ResultadoLoteSmartV2:
    """Resultado consolidado de procesar uno o varios archivos PDF."""

    resultados: tuple[ResultadoArchivoSmartV2, ...]

    @property
    def total_archivos(self) -> int:
        return len(self.resultados)

    @property
    def total_paginas(self) -> int:
        return sum(r.total_paginas for r in self.resultados)

    @property
    def paginas_con_numero(self) -> int:
        return sum(r.paginas_con_numero for r in self.resultados)

    @property
    def cobertura_numeracion(self) -> float:
        if self.total_paginas == 0:
            return 0.0
        return (self.paginas_con_numero / self.total_paginas) * 100.0


class MotorExtraccionSmart(Protocol):
    """Contrato común para motores de extracción multi-pasada."""

    nombre: str

    def procesar_lote(
        self,
        imagenes_por_hoja: list[tuple[int, bytes]],
        opciones: OpcionesSmartV2,
    ) -> list[ResultadoPasadasHoja]:
        """Ejecuta las pasadas de numeración, geometría y OCR sobre un PDF."""
        ...


class RefinadorMarkdownOpcional(Protocol):
    """Contrato desacoplado para una eventual Pasada 5 opcional (ADR-01)."""

    nombre: str

    def refinar(self, markdown_base: str, datos: ResultadoPasadasHoja) -> str:
        """Pule el Markdown ensamblado sin acoplar el núcleo local a una API."""
        ...
