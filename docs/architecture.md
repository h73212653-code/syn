# Arquitectura

SYN es un reproductor de música local para terminal con interfaz TUI construida sobre [Textual](https://textual.textualize.io/). Requiere Python 3.11 o posterior.

## Vista general

```text
syn/
├── __main__.py     entrada: CLI y arranque
├── app.py          UI Textual (SynApp)
├── widgets.py      widgets de la interfaz
├── cover_widget.py widget de carátulas
├── theme.py        temas visuales
├── config.py       configuración
├── library.py      biblioteca de música
├── player.py       reproducción
├── audio.py        backends de audio
├── terminal.py     capacidades de la terminal
├── capabilities.py detección de terminal
├── lyrics.py       letras
├── mpris.py        MPRIS2 (D-Bus)
├── transcode.py    transcodificación M4A
├── artwork.py      extracción de carátulas
└── visuals.py      logo
```

## Módulos principales

### Configuración y arranque

- **`config.py`** — Carga y valida la configuración desde `~/.config/syn/config.toml` (o `SYN_CONFIG`), aplica los perfiles (`[profile.<nombre>]`) y procesa los argumentos de la CLI. `syn --check-config` muestra la configuración resuelta; los errores de validación indican archivo, clave y tipo esperado.
- **`__main__.py`** — Punto de entrada del comando `syn`: arma la configuración final (CLI + archivo + entorno) y lanza la aplicación.

### Interfaz (UI)

- **`app.py`** — La aplicación Textual (`SynApp`). Acepta inyección del `player`, del servidor MPRIS y de la función de letras, lo que permite probar la UI sin audio, sin D-Bus y sin red.
- **`widgets.py`** — Widgets reutilizables de la interfaz.
- **`cover_widget.py`** — Widget de carátulas (requiere la extra `[covers]`; sin soporte gráfico cae a modo texto/bloques).
- **`theme.py`** — Definición y selección de temas (`theme_index` en la configuración).
- **`visuals.py`** — Logo ASCII (requiere la extra `[logo]`).

### Terminal y capacidades

- **`terminal.py`** — Sondeo temprano de capacidades gráficas de la terminal (antes de construir la UI).
- **`capabilities.py`** — Detección de la terminal: kitty, truecolor, color básico. SYN está optimizado para Kitty, pero funciona en cualquier terminal; las carátulas en gráficos solo aparecen donde hay soporte.

### Música y reproducción

- **`library.py`** — Escaneo recursivo del directorio de música (configurable con `music_dir`, `--music-dir`, `--no-recursive` o `SYN_MUSIC_DIR`) y lectura de metadatos con `mutagen`.
- **`player.py`** — Máquina de estados de reproducción (reproducir, pausar, siguiente, anterior, volumen, etc.) sobre un backend de audio inyectado.
- **`audio.py`** — Backends de audio: `PygameBackend` (salida real vía `pygame-ce`) y `DummyBackend` (silencioso, para pruebas), más la factoría `create_backend`. La selección se hace con `audio_backend` / `SYN_AUDIO_BACKEND` (`auto`, `pygame`, `dummy`).

### Servicios externos

- **`lyrics.py`** — Letras desde LRCLIB. Solo se consulta si `lyrics = true` y no hay modo offline (`SYN_OFFLINE`). Ver [PRIVACY.md](../PRIVACY.md).
- **`mpris.py`** — Servidor D-Bus MPRIS2 (opcional, extra `[mpris]`). Solo comunicación local.
- **`transcode.py`** — Convierte M4A a FLAC con `ffmpeg` y guarda el resultado en caché (`~/.cache/syn/transcode` o `XDG_CACHE_HOME`).
- **`artwork.py`** — Extracción de carátulas embebidas en los ficheros; requiere Pillow (extra `[covers]`).

## Reglas de dependencias

Los módulos base **no importan dependencias opcionales a nivel de módulo**. Las dependencias opcionales (`textual-image`, `pillow`, `pyfiglet`, `jeepney`) se importan de forma perezosa o dentro de guardas, de modo que SYN funciona igualmente sin ninguna extra instalada:

- Sin carátulas gráficas, la interfaz cae a modo texto/bloques.
- Sin `jeepney`, no hay MPRIS.
- Sin `pyfiglet`, no hay logo ASCII.

## Reglas de pruebas

El directorio `tests/` usa `pytest` (con `pytest-asyncio` para pruebas asíncronas). Las reglas son estrictas:

- Las pruebas usan el **backend dummy**, nunca audio real.
- Las pruebas **no usan la red**: todo acceso externo está mockeado.
- Los archivos temporales se crean con los fixtures de pytest (`tmp_path`), nunca en el equipo real del usuario.

## Herramientas de desarrollo

El directorio `tools/` contiene utilidades de desarrollo (por ejemplo, el banco de pruebas de rendimiento). Los comandos de calidad (`ruff`, `mypy`, `pytest`) se documentan en [CONTRIBUTING.md](../CONTRIBUTING.md).
