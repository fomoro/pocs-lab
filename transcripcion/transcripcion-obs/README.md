# Transcripción OBS

- Actualizado: el 2026-11-27 15:26
- Rol de ejecución: Actualización de ejemplos en documentación
- Autor: Jeff (asistenta IA del Sr. Wolfan)

Proyecto para transcribir grabaciones locales de OBS (`.mkv`, `.mp4`, etc.) a texto plano en español sin subir archivos a la nube.

El motor actual es `openai-whisper`, encapsulado dentro de `transcripcion_obs/motores/` detrás de un contrato común (`MotorTranscripcion`). Así puedes reemplazar o sumar otra librería en el futuro (por ejemplo `faster-whisper` o `whisper.cpp`) sin cambiar la interfaz de uso.

## Estructura

- `transcribir.py`: punto de entrada por línea de comandos.
- `transcripcion_obs/contratos.py`: DTOs (`OpcionesTranscripcion`, `ResultadoTranscripcion`) y protocolo `MotorTranscripcion`.
- `transcripcion_obs/servicio.py`: validaciones de archivo de entrada y `ffmpeg`, y orquestación.
- `transcripcion_obs/motores/`: implementaciones de motores de transcripción (`whisper_local.py` actualmente).
- `entrada/` y `salida/`: carpetas opcionales de trabajo local (ignoradas en Git).

## Requisitos verificados en este equipo

- `Python 3.15.0`
- `FFmpeg` disponible en el `PATH`
- `openai-whisper 20250625` y `torch 2.15.0+cpu` (`cuda: False`)

Si prefieres aislar las dependencias dentro de la carpeta del proyecto con un entorno virtual propio:

```powershell
python -m venv .venv
./.venv/Scripts/python.exe -m pip install -r requirements.txt
```

## Uso básico

Para transcribir un video de OBS y guardar el `.txt` en la misma carpeta del video:

```powershell
python transcribir.py "C:\ruta\a\nombre_de_tu_video.mkv"
```

Para transcribir desde `entrada/` con mayor precisión (`medium`) y guardar el `.txt` en `salida/`:

```powershell
python transcribir.py "entrada\2026-11-26 08-32-13.mp4" --modelo medium --salida salida
```

Opciones útiles:

- `--modelo medium`: usa el modelo `medium` para mayor precisión en español (por defecto usa `small` porque este equipo corre PyTorch en CPU; también puedes usar `base`).
- `--idioma Spanish`: idioma fijo para evitar autodetección (valor por defecto).
- `--formato txt`: formato de salida (`txt`, `srt`, `vtt`, `tsv`, `json`; por defecto `txt`).
- `--salida salida`: guarda la transcripción en otra carpeta en lugar de junto al video.
- `--motor whisper`: selecciona el motor registrado en `transcripcion_obs/motores/`.
- `--progreso barra`: muestra una barra de avance con porcentaje y tiempo estimado (`barra` por defecto, `texto` imprime frases en vivo o `silencio` oculta el progreso).

## Cómo agregar otro motor en el futuro

1. Crea un módulo nuevo en `transcripcion_obs/motores/` que implemente `MotorTranscripcion` (método `transcribir`).
2. Regístralo en `MOTORES_DISPONIBLES` dentro de `transcripcion_obs/motores/__init__.py`.
3. Ejecuta con `--motor <nuevo_motor>`.

## Pruebas

```powershell
python -m unittest discover -s tests -v
```
