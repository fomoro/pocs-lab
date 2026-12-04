"""Pruebas unitarias para el flujo desacoplado de transcripción."""

import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from transcribir import construir_parser
from transcripcion_obs.contratos import OpcionesTranscripcion, ResultadoTranscripcion
from transcripcion_obs.motores import crear_motor, listar_motores
from transcripcion_obs.motores.whisper_local import MotorWhisperLocal
from transcripcion_obs.servicio import transcribir_archivo


class MotorFalso:
    """Motor doble de prueba para verificar el desacoplamiento."""

    nombre = "falso"

    def __init__(self) -> None:
        self.llamadas: list[tuple[Path, Path, OpcionesTranscripcion]] = []

    def transcribir(
        self,
        ruta_entrada: Path,
        carpeta_salida: Path,
        opciones: OpcionesTranscripcion,
    ) -> ResultadoTranscripcion:
        self.llamadas.append((ruta_entrada, carpeta_salida, opciones))
        archivo_salida = carpeta_salida / f"{ruta_entrada.stem}.{opciones.formato_salida}"
        archivo_salida.write_text("texto de prueba", encoding="utf-8")
        return ResultadoTranscripcion(
            archivo_entrada=ruta_entrada,
            archivo_salida=archivo_salida,
            motor=self.nombre,
            modelo=opciones.modelo,
            idioma=opciones.idioma,
        )


class PruebasTranscripcionObs(unittest.TestCase):
    def test_registro_motores_incluye_whisper(self) -> None:
        self.assertIn("whisper", listar_motores())
        motor = crear_motor("whisper")
        self.assertEqual(motor.nombre, "whisper")

    def test_motor_desconocido_lanza_error(self) -> None:
        with self.assertRaises(ValueError):
            crear_motor("inexistente")

    def test_falla_si_no_existe_archivo_entrada(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            inexistente = Path(tmp) / "no_existe.mkv"
            with self.assertRaises(FileNotFoundError):
                transcribir_archivo(inexistente, motor=MotorFalso())

    def test_falla_si_no_hay_ffmpeg(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            video = Path(tmp) / "grabacion.mkv"
            video.write_bytes(b"")
            with patch("transcripcion_obs.servicio.shutil.which", return_value=None):
                with self.assertRaises(RuntimeError):
                    transcribir_archivo(video, motor=MotorFalso())

    def test_delega_en_motor_y_guarda_junto_al_video_por_defecto(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            video = Path(tmp) / "clase_obs.mkv"
            video.write_bytes(b"")
            motor_falso = MotorFalso()

            with patch("transcripcion_obs.servicio.shutil.which", return_value="ffmpeg"):
                resultado = transcribir_archivo(video, motor=motor_falso)

            self.assertEqual(resultado.motor, "falso")
            self.assertEqual(resultado.archivo_salida, video.resolve().with_suffix(".txt"))
            self.assertTrue(resultado.archivo_salida.is_file())
            self.assertEqual(len(motor_falso.llamadas), 1)

    def test_cli_usa_valores_por_defecto_esperados(self) -> None:
        parser = construir_parser()
        args = parser.parse_args(["grabacion.mkv"])
        self.assertEqual(args.entrada, Path("grabacion.mkv"))
        self.assertEqual(args.modelo, "small")
        self.assertEqual(args.idioma, "Spanish")
        self.assertEqual(args.formato, "txt")
        self.assertEqual(args.motor, "whisper")
        self.assertEqual(args.progreso, "barra")
        self.assertIsNone(args.salida)

    def test_motor_whisper_usa_fp16_false_sin_cuda_y_escribe_salida(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            carpeta = Path(tmp)
            video = carpeta / "demo.mkv"
            video.write_bytes(b"")

            transcribe_calls: list[dict] = []
            writer_calls: list[tuple[dict, str]] = []

            class ModeloSimulado:
                def transcribe(self, audio: str, **kwargs: object) -> dict:
                    transcribe_calls.append({"audio": audio, **kwargs})
                    return {"text": "hola mundo"}

            def fake_writer(result: dict, audio_path: str) -> None:
                writer_calls.append((result, audio_path))
                (carpeta / "demo.txt").write_text(result["text"], encoding="utf-8")

            fake_torch = SimpleNamespace(cuda=SimpleNamespace(is_available=lambda: False))
            fake_whisper = SimpleNamespace(load_model=lambda nombre: ModeloSimulado())
            fake_whisper_utils = SimpleNamespace(get_writer=lambda fmt, out: fake_writer)

            with patch.dict(
                sys.modules,
                {
                    "torch": fake_torch,
                    "whisper": fake_whisper,
                    "whisper.utils": fake_whisper_utils,
                },
            ):
                resultado = MotorWhisperLocal().transcribir(
                    video,
                    carpeta,
                    OpcionesTranscripcion(modelo="medium", idioma="Spanish", formato_salida="txt"),
                )

            self.assertEqual(resultado.archivo_salida, carpeta / "demo.txt")
            self.assertEqual(transcribe_calls[0]["fp16"], False)
            self.assertEqual(transcribe_calls[0]["language"], "Spanish")
            self.assertIs(transcribe_calls[0]["verbose"], False)
            self.assertEqual(len(writer_calls), 1)

    def test_motor_whisper_soporta_modo_texto_y_rechaza_modo_invalido(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            carpeta = Path(tmp)
            video = carpeta / "demo.mkv"
            video.write_bytes(b"")

            transcribe_calls: list[dict] = []

            class ModeloSimulado:
                def transcribe(self, audio: str, **kwargs: object) -> dict:
                    transcribe_calls.append({"audio": audio, **kwargs})
                    return {"text": "hola"}

            def fake_writer(result: dict, audio_path: str) -> None:
                (carpeta / "demo.txt").write_text(result["text"], encoding="utf-8")

            fake_torch = SimpleNamespace(cuda=SimpleNamespace(is_available=lambda: False))
            fake_whisper = SimpleNamespace(load_model=lambda nombre: ModeloSimulado())
            fake_whisper_utils = SimpleNamespace(get_writer=lambda fmt, out: fake_writer)

            with patch.dict(
                sys.modules,
                {
                    "torch": fake_torch,
                    "whisper": fake_whisper,
                    "whisper.utils": fake_whisper_utils,
                },
            ):
                MotorWhisperLocal().transcribir(
                    video,
                    carpeta,
                    OpcionesTranscripcion(progreso="texto"),
                )
                with self.assertRaises(ValueError):
                    MotorWhisperLocal().transcribir(
                        video,
                        carpeta,
                        OpcionesTranscripcion(progreso="invalido"),
                    )

            self.assertIs(transcribe_calls[0]["verbose"], True)


if __name__ == "__main__":
    unittest.main()
