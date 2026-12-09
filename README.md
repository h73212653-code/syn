# SYN 🎵

<p align="center">
  <img src="assets/icon-syn.png" alt="Icono de SYN" width="110">
</p>

<p align="center">
  <img src="assets/SYN.png" alt="SYN Reproductor TUI" width="420">
  <img src="assets/syn2.png" alt="SYN Reproductor TUI" width="420">
</p>

### 🔗 Repositorio
[https://github.com/h73212653-code/syn](https://github.com/h73212653-code/syn)

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11%2B-blue.svg" alt="Python">
  <img src="https://img.shields.io/badge/Textual-TUI-purple.svg" alt="Textual">
  <img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License">
  <a href="https://github.com/h73212653-code/syn/actions/workflows/ci.yml"><img src="https://img.shields.io/badge/CI-passing-brightgreen.svg" alt="CI"></a>
</p>

Reproductor de música local ultraligero y elegante para la terminal, construido con **Textual**. Funciona en **cualquier terminal** (Kitty, Ghostty, Alacritty, GNOME Terminal, xterm…); en Kitty y Ghostty aprovecha el protocolo gráfico para carátulas de alta resolución y en el resto degrada con elegancia a dibujo por bloques.

- 🖼️ **Protocolo Gráfico Nativo (TGP):** Carátulas en alta resolución directamente en tu terminal.
- 🎵 **Soporte Universal:** MP3, FLAC, WAV, OGG, Opus y M4A con extracción de metadatos mediante **Mutagen**.
- 🔎 **Búsqueda global:** pulsa `/` y filtra por título, artista, álbum o carpeta sin importar dónde esté la canción.
- 🎤 **Letras sincronizadas:** con `l` se resalta la línea que suena y el panel se desplaza solo (si la versión coincide).
- ⚡ **Alto Rendimiento:** Consumo mínimo de CPU y RAM, con repintado inteligente bajo demanda.
- 🎨 **Modo Transparente:** Integración perfecta con fondos translúcidos y difuminados de Kitty.

---

## 🚀 Instalación Rápida

### Opción A: pip (cualquier distro con Python 3.11+)

```bash
python3 -m pip install syn-tui            # mínimo: reproductor + MPRIS opcional
python3 -m pip install "syn-tui[all]"     # con carátulas, logo y MPRIS
```

Extras disponibles: `covers` (Pillow + textual-image), `logo` (pyfiglet),
`mpris` (jeepney) y `all`. Instala también el paquete en un entorno virtual
si tu distro protege el Python del sistema.

### Opción B: instaladores por distro (clonan el repositorio)

### 1. Arch Linux / CachyOS / Manjaro
```bash
git clone https://github.com/h73212653-code/syn.git ~/syn
cd ~/syn
./install-cachyos.sh
```

### 2. Debian / Ubuntu / Linux Mint / Pop!_OS
```bash
git clone https://github.com/h73212653-code/syn.git ~/syn
cd ~/syn
./install-debian.sh
```
Necesitas **Debian 12+** o **Ubuntu 24.04+** (Python 3.11 o superior).
El instalador detecta tu versión, instala lo que falte con `apt`, crea el
entorno virtual y comprueba al final que SYN arranca.

### 3. Fedora / Nobara (Universal)
```bash
git clone https://github.com/h73212653-code/syn.git ~/syn
cd ~/syn
./install.sh
```

---

## 📥 Descarga de música: opcional y bajo tu responsabilidad

SYN **no descarga nada**: es un reproductor de música local. Si quieres
escuchar contenido descargado, la guía [docs/youtube.md](docs/youtube.md)
explica cómo usar herramientas externas como `yt-dlp`, con el aviso legal
completo y los pasos para cada distro.

El mismo autor mantiene
[synget](https://github.com/h73212653-code/synget), un proyecto **separado**
de SYN para descarga de música. Es completamente opcional: SYN funciona igual
sin synget ni ninguna otra herramienta de descarga.

---

## 📋 Guía Detallada de Instalación por Distro

### Instalación en Debian / Ubuntu
El instalador hace todo, pero si prefieres ver los requisitos:
```bash
sudo apt update
sudo apt install python3 python3-venv python3-pip kitty git ffmpeg
```
Luego:
```bash
cd ~/syn
./install-debian.sh
```

Opciones útiles:
```bash
./install-debian.sh --sin-kitty   # si ya usas otra terminal
./install-debian.sh --sin-apt     # si gestionas los paquetes tú
```

| Distro | Python | Estado |
| :--- | :--- | :--- |
| Debian 13 (trixie) | 3.13 | ✅ Probado |
| Debian 12 (bookworm) | 3.11 | ✅ Probado |
| Ubuntu 24.04 LTS | 3.12 | ✅ Probado |
| Ubuntu 22.04 LTS | 3.11 | ✅ Probado (desde `universe`) |
| Linux Mint 22 / Pop!_OS 24.04 | 3.12 | ✅ Compatible |
| Debian 11 / Ubuntu 20.04 | 3.9 / 3.8 | ❌ Python antiguo (ver abajo) |

> En Python 3.11 se instala `textual-image` 0.12, la última versión compatible
> con esa versión de Python. Las carátulas funcionan igual; en 3.12+ se usa 0.14.

Si tu Python es más antiguo que 3.11, el instalador te avisa y no rompe nada.
Para arreglarlo en Ubuntu 22.04 o Debian 12 con un Python más nuevo:
```bash
sudo add-apt-repository ppa:deadsnakes/ppa   # solo Ubuntu
sudo apt update && sudo apt install python3.12 python3.12-venv
./install-debian.sh
```

### Instalación en Fedora / Nobara
Requisitos del sistema:
```bash
sudo dnf install kitty python3 python3-pip pipewire pipewire-pulseaudio git @development-tools ffmpeg
```

### Instalación en CachyOS / Arch Linux
CachyOS usa `pacman`:
```bash
sudo pacman -S --needed --noconfirm kitty python python-pip pipewire pipewire-pulse git libpulse base-devel ffmpeg
```

---

## 🕹️ Arrancar

El instalador crea el comando global `syn`. Escríbelo en cualquier terminal:

```bash
syn
```

Para abrir SYN en una ventana dedicada de Kitty con soporte gráfico completo:
```bash
syn-kitty
```

También puedes ejecutarlo sin instalarlo:
```bash
./bin/syn
./bin/syn-kitty
```

---

## 📊 Consumo

Medido con `tools/benchmark.py` en Arch Linux (Intel i7-10510U, 8 hilos),
ventana de 120×40, biblioteca de 120 pistas y ventanas de muestreo de 10 s
(SYN 1.5.0):

| Estado | Modo normal | Gaming Mode |
| --- | ---: | ---: |
| Abierto en reposo | 71,6 MB · ~0,1 % | **49,6 MB** · ~0,2 % |
| Reproduciendo | 97,3 MB · ~0,9 % | **60,0 MB** · ~1,1 % |

El Gaming Mode arrancado con `syn --game-mode` ahorra un **31 % de RAM en
reposo** y un **38 % reproduciendo**, porque no carga Pillow, textual-image ni
pyfiglet. Pulsar `g` en caliente libera RAM al instante (unos 15 MB desde la
reproducción), pero los módulos ya importados siguen en memoria; para el
consumo mínimo hay que arrancar directamente en modo ligero.

### Medir tu propio equipo

```bash
.venv/bin/python tools/benchmark.py --label "mi equipo"
.venv/bin/python tools/benchmark.py --music-dir ~/Música --gaming
.venv/bin/python tools/benchmark.py --start-in-gaming --json /tmp/syn-gaming.json
```

La prueba arranca SYN real en un pseudo-terminal, reproduce una pista y
muestrea CPU y RSS desde `/proc`. Usa el driver `dummy` de SDL para no hacer
ruido y que el resultado no dependa del servidor de sonido. Compara siempre
mediciones hechas en la misma máquina y con la misma biblioteca.

---

## 🎮 Gaming Mode

Pensado para jugar sin que el reproductor compita por CPU, RAM o disco:

```bash
syn --game-mode      # arranca ligero
syn --no-covers      # interfaz normal, pero sin carátulas
```

| | Interfaz normal | Gaming Mode |
| :--- | :---: | :---: |
| Carátulas y portadas generadas | ✅ | ❌ |
| Logo y preparación de carátulas | ✅ | ❌ |
| Letras sincronizadas | ✅ | ❌ |
| Lista, búsqueda, progreso y volumen | ✅ | ✅ |
| MPRIS y teclas multimedia | ✅ | ✅ |

Dentro de SYN, `g` alterna entre ambos modos sin reiniciar. Al volver al modo
normal se recarga solo la carátula de la pista actual. El Gaming Mode mantiene
la reproducción, el control de volumen, la búsqueda y los controles MPRIS.

---

## 🎵 Música

SYN **detecta tu biblioteca automáticamente**: prueba `$XDG_MUSIC_DIR`,
`~/Música`, `~/Musica` y `~/Music`, y usa la primera que contenga audio.
Puedes fijar otra carpeta con:

```bash
syn --music-dir ~/OtraCarpeta --no-recursive
SYN_MUSIC_DIR=~/OtraCarpeta syn
```

### Configuración

Hay un `config.toml` en el repositorio y uno opcional de usuario en
`~/.config/syn/config.toml` (copia `config.example.toml` para empezar). Las
claves principales:

```toml
music_dir = "~/Música"   # opcional: si se omite, se autodetecta
recursive = true
game_mode = false
covers = true
volume = 1.0
```

Para ver qué configuración queda al final y validar el archivo:

```bash
syn --check-config
```

Si un valor es inválido, SYN indica el archivo, la clave y el error exacto.
También hay **perfiles** (`--profile` o `SYN_PROFILE`) para guardar ajustes
por terminal o distro; `config.example.toml` incluye ejemplos listos
(kitty, arch, debian, fedora, minimo, gaming).

La búsqueda acepta **MP3, FLAC, WAV, OGG, Opus y M4A**. Las carátulas se extraen de las etiquetas del archivo.

> **M4A/AAC** se decodifica a FLAC con `ffmpeg`, porque SDL_mixer no lo
> reproduce directamente. La primera reproducción tarda un segundo extra y la
> conversión queda en `~/.cache/syn/transcode`; después es instantánea.
> Si no tienes `ffmpeg`: `sudo pacman -S ffmpeg`, `sudo apt install ffmpeg`
> o `sudo dnf install ffmpeg`.

---

## 📥 ¿Y si quiero descargar música de YouTube?

SYN no descarga nada. Descarga contenido de terceros **puede infringir los
términos de servicio de YouTube y los derechos de autor**: la decisión y la
responsabilidad son siempre tuyas. Para contenido propio, libre o con permiso
del titular, la guía completa está en
[docs/youtube.md](docs/youtube.md): instalación de `yt-dlp` por distro,
cuándo (y cómo verificar) hace falta Deno y cómo apuntar SYN a la carpeta
descargada.

---

## ⌨️ Controles

| Tecla | Acción |
| :--- | :--- |
| `↑` / `↓` o `k` / `j` | Navegar por la lista |
| `/` | Buscar en toda la música (título, artista, álbum o carpeta) |
| `Ctrl+F` | Abrir la búsqueda (alternativa a `/`, útil según el teclado) |
| `Esc` | Cerrar la búsqueda y volver a la carpeta |
| `Enter` | Reproducir la pista seleccionada |
| `Espacio` | Pausar / reanudar |
| `n` / `p` | Siguiente / anterior |
| `←` / `→` | Cambiar de carpeta (pestañas automáticas) |
| `l` | Mostrar / ocultar la letra de la canción |
| `g` | Alternar Gaming Mode (sin carátulas, logo ni letras) |
| `y` / `u` | Subir / bajar el volumen (5%) |
| `m` | Silenciar / restaurar sonido |
| `t` | Activar / desactivar fondo transparente |
| `q` | Salir |

### 🔎 Búsqueda

Pulsa `/` en cualquier momento y escribe. SYN busca a la vez en **todas las
carpetas** y muestra los resultados según coincidan con el título, el artista,
el álbum o el nombre de la carpeta:

- No importan los acentos: `cancion` encuentra «Canción».
- Varias palabras funcionan como filtros: `daft discovery` acota a ese álbum.
- `Enter` salta de la barra a los resultados para moverte con `↑`/`↓` y
  reproducir con `Enter`.
- `Esc` cierra la búsqueda y te devuelve a la carpeta donde estabas.
- Mientras escribes, el logo deja su sitio para que quepan más resultados.
- Si tu teclado escribe `/` con `Mayús+7` y no responde, usa `Ctrl+F`.

---

## 🪟 Integración con el escritorio (MPRIS)

SYN publica lo que suena por MPRIS2 con el nombre `org.mpris.MediaPlayer2.syn`,
así que cualquier cliente compatible lo detecta solo, sin configuración:

- **Dynamic Island** de KDE Plasma: título, artista, carátula y progreso.
- Applet de medios de Plasma, widgets de escritorio y teclas multimedia.
- `playerctl` y cualquier otro cliente MPRIS.

Los controles de la isla funcionan de verdad: reproducir/pausar, siguiente,
anterior, parar y volumen. Si el escritorio no tiene D-Bus, SYN sigue igual.

---

## 🌊 niri + DMS (transparencia y blur)

SYN se ve translúcido y con el fondo desenfocado en niri 26.04 o superior.
Todo se configura con un comando:

```bash
./setup-niri.sh
```

El script hace tres cosas y puedes repetirlo sin miedo:

1. Copia `niri/syn.kdl` a `~/.config/niri/syn.kdl` y lo incluye desde tu
   `config.kdl`.
2. Pone `background_opacity 0.75` en `~/.config/kitty/kitty.conf` si estaba a
   `1.0` (opaco).
3. Valida la configuración con `niri validate`.

La regla de niri usa `background-effect { blur true }`, que es el blur real del
compositor, y `draw-border-with-background false`, sin el cual niri pinta un
rectángulo opaco detrás de la ventana y la transparencia no se ve.

Después cierra **todas** las ventanas de Kitty y vuelve a abrir con `syn-kitty`:
la opacidad se lee al arrancar cada ventana.

Si usas una versión de niri anterior a 26.04, borra el bloque
`background-effect` de `~/.config/niri/syn.kdl`; la transparencia seguirá
funcionando, solo que sin desenfoque.

---

## 🔄 Actualizaciones seguras

Según cómo hayas instalado SYN:

- **pip:** `pip install -U syn-tui` (o `syn-tui[covers,logo,mpris]`).
- **AUR/pacman:** `pacman -Syu syn-tui` (y `yay -Syu` si la gestionas tú).
- **Clonación del repositorio:**

```bash
cd ~/syn
./update.sh
```

El script no sobrescribe nada a ciegas:

- **Aborta** si tienes cambios locales sin commitear.
- Crea una **copia de seguridad** del repositorio y del entorno virtual antes
  de tocar nada (se conservan las 5 últimas en `~/.local/state/syn/backups/`).
- Solo hace `git pull --ff-only`: si tu rama se desvió, no modifica nada.
- Si algo falla después, recupera la versión anterior con:

```bash
./update.sh --rollback
```

---

## 📚 Documentación

| Documento | Contenido |
| :--- | :--- |
| [Sitio web](https://h73212653-code.github.io/syn/) | Esta documentación en la web (GitHub Pages) |
| [docs/architecture.md](docs/architecture.md) | Arquitectura, inyección de dependencias y nuevos backends de audio |
| [docs/youtube.md](docs/youtube.md) | Descarga de música opcional, `yt-dlp`, Deno y aviso legal |
| [PRIVACY.md](PRIVACY.md) | Qué datos salen de tu máquina (letras, carátulas, MPRIS) |
| [SECURITY.md](SECURITY.md) | Cómo reportar vulnerabilidades |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Guía de desarrollo y pruebas |
| [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) | Código de conducta |

---

## 🛠️ Problemas frecuentes

Ante cualquier problema, empieza por:

```bash
syn --doctor
```

Diagnostica Python, el servidor de sonido, FFmpeg, la terminal, D-Bus y las
dependencias opcionales, y propone una solución concreta para cada aviso.

- **No hay sonido:** comprueba que PipeWire/PulseAudio esté activo con `pactl info`.
- **En Ubuntu 22.04 el instalador dice que Python es antiguo:** esa versión trae
  Python 3.10 y SYN necesita 3.11+. Instala uno más nuevo:
  ```bash
  sudo add-apt-repository ppa:deadsnakes/ppa
  sudo apt update && sudo apt install python3.12 python3.12-venv
  ./install-debian.sh
  ```
- **`error: externally-managed-environment` al usar pip:** es la protección de
  Debian/Ubuntu. No instales con `pip` del sistema; usa `./install-debian.sh`,
  que crea un entorno virtual propio en `.venv`.
- **`syn-kitty` dice que Kitty no está instalado:** `syn-kitty` es opcional;
  `syn` funciona en cualquier terminal. Instala Kitty solo si quieres la
  ventana con soporte gráfico completo.
- **La portada sale mal o en bloques:** no es un error: en terminales sin
  protocolo gráfico (Kitty/Ghostty) SYN dibuja la carátula con bloques de
  reserva. En Alacritty/WezTerm/GNOME Terminal funciona todo lo demás igual.
- **No aparecen canciones:** SYN autodetecta `~/Música`, `~/Musica`,
  `~/Music` o `$XDG_MUSIC_DIR`; si no está ninguna, fija la carpeta con
  `syn --music-dir` o `music_dir` en la configuración y comprueba con
  `syn --check-config`.
- **La isla o el applet no muestra SYN:** comprueba que solo hay una instancia
  abierta y que `busctl --user list | grep mpris` muestra
  `org.mpris.MediaPlayer2.syn`.
- **Fuente rara en el logo:** SYN usa caracteres Unicode de bloque; no necesita una Nerd Font.
