# Changelog

## Sin publicar

### Nuevo
- **`syn --doctor`**: diagnóstico completo del entorno (Python, motor de
  audio, servidor de sonido PipeWire/PulseAudio/ALSA, FFmpeg, terminal,
  D-Bus/MPRIS, carpeta de música y dependencias opcionales). Cada problema
  incluye una solución concreta (comando o cambio de configuración). Las
  sondas son inyectables, por lo que las pruebas simulan cualquier sistema.

### CI y empaquetado
- **Instalador probado en contenedor limpio**: la CI ejecuta
  `install-debian.sh --sin-apt --sin-kitty` sobre `debian:trixie` y
  verifica lanzadores, acceso directo y arranque de `syn`.
- **Validación AUR**: la CI comprueba la sintaxis de los PKGBUILD con
  `namcap` y que `pkgver` coincide con la versión del proyecto.
- **shellcheck** sobre instaladores, `update.sh` y lanzadores (con las
  correcciones necesarias para pasar limpio).
- **PKGBUILD de la AUR actualizado a 1.5.0** con el checksum del tarball
  de la etiqueta.

### Documentación
- Tabla de consumo del README remesida con `tools/benchmark.py` sobre
  1.5.0 (Gaming Mode ahorra un 31 % de RAM en reposo y un 38 % reproduciendo).
- README: `syn --doctor` en «Problemas frecuentes» y formas de actualizar
  según el método de instalación (pip, pacman/AUR o `./update.sh`).

## 1.5.0 — 2026-12-09

### Arquitectura y empaquetado
- **Audio desacoplado**: nuevo `syn/audio.py` con la interfaz `AudioBackend`,
  `PygameBackend` (import perezoso) y `DummyBackend` (silencioso, para
  pruebas). `Player` es ahora una máquina de estados sobre un backend
  inyectable; `SynApp` acepta `player`, `mpris` y `lyrics_fetcher` por
  inyección de dependencias, de modo que otros reproductores o tests pueden
  sustituir cualquier pieza sin tocar la interfaz.
- **Empaquetado moderno** con hatchling y `pyproject.toml` completo: extras
  `covers`, `logo`, `mpris`, `all` y `dev`; la instalación mínima ya no obliga
  a Pillow, pyfiglet ni jeepney. Versión única en `syn/__init__.py` (la leen
  `pyproject.toml`, `config.py` y el User-Agent de letras).
- **Compatibilidad de terminales**: nuevo `syn/capabilities.py` detecta
  Kitty, Ghostty, protocolo gráfico y profundidad de color; la carátula
  degrada a bloques en cualquier otra terminal en vez de exigir Kitty.
- **Actualizaciones seguras**: `update.sh` comprueba que no haya cambios
  locales, crea una copia de seguridad del repositorio y del venv antes de
  actualizar, solo hace `git pull --ff-only` y añade `--rollback` para volver
  a la última copia.
- **Configuración validada**: cada clave del TOML se comprueba con errores
  que indican archivo, clave y tipo esperado; hay `syn --check-config`,
  `config.example.toml` comentado y perfiles (`--profile`, `SYN_PROFILE`)
  por terminal o distro. `music_dir` ya no viene fijado: se autodetecta en
  `$XDG_MUSIC_DIR`, `~/Música`, `~/Musica` y `~/Music`.
- **Funciones opcionales de verdad**: carátulas, logo, MPRIS y descarga
  externa son opcionales; se pueden desactivar por configuración
  (`covers`, `mpris`, `lyrics`, `offline`), variables de entorno o CLI.

### Calidad
- **Banco de pruebas completo**: 253 pruebas en `tests/` (configuración,
  audio, reproductor, biblioteca, letras, transcodio, MPRIS, CLI e interfaz
  Textual) que corren sin red, sin servidor de sonido y sin dispositivos:
  cobertura del **84 %**.
- **CI multi-distro** (`.github/workflows/ci.yml`): ruff + mypy en cada
  push/PR y la suite completa en contenedores de Ubuntu, Debian, Fedora y
  Arch, con informe de cobertura y verificación del empaquetado.
- **Release automatizada** (`.github/workflows/release.yml`): al etiquetar
  `vX.Y.Z` se construyen sdist y wheel, se generan `SHA256SUMS.txt`, se
  extraen las notas del CHANGELOG y se publica la GitHub Release; la subida
  a PyPI usa confianza federada y queda opcional.
- **Herramientas modernas**: `ruff` (check + format) y `mypy` en verde sobre
  todo el código, con su configuración en `pyproject.toml`.

### Documentación
- Nuevos `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `PRIVACY.md`,
  `docs/architecture.md` y plantillas de issues/PR en `.github/`.
- `docs/youtube.md` sustituye la guía de descarga del README: SYN no
  descarga nada, `yt-dlp` es externo y opcional y el aviso legal deja claro
  que la responsabilidad es del usuario.
- El User-Agent de las letras ahora se deriva de la versión del proyecto.

### Rendimiento
- **Gaming Mode** (`syn --game-mode` o tecla `g`): interfaz ligera sin
  carátulas, logo, letras ni trabajo de imágenes en segundo plano. Mantiene
  reproducción, volumen, búsqueda, lista y MPRIS. Medido con el nuevo
  `tools/benchmark.py`: **80,1 → 58,5 MB en reposo** y **98,0 → 60,9 MB
  reproduciendo** (fixture de 120 pistas, ventanas de 10 s).
- **Importación perezosa**: Pillow, textual-image y pyfiglet solo se cargan en
  la interfaz normal. Al arrancar en Gaming Mode no se importan en absoluto.
- **`--no-covers`** y `covers = false`: quita las carátulas sin renunciar al
  logo ni a las letras; tampoco carga Pillow.
- **Banco de pruebas reproducible** (`tools/benchmark.py`): arranca SYN real en
  un pseudo-terminal y mide CPU/RAM en reposo, reproduciendo y en Gaming Mode.
- El logo ya no se renderiza en `compose()`: se calcula tras el primer repintado
  y solo si el modo normal lo necesita.

### Nuevas funciones
- **Opus y M4A**: la biblioteca reconoce `.opus` y `.m4a` además de MP3,
  FLAC, WAV y OGG. Opus se reproduce de forma nativa; M4A/AAC (iTunes,
  Apple Music, grabaciones de móvil) se decodifica a FLAC con `ffmpeg` la
  primera vez y queda en caché (`~/.cache/syn/transcode`), así que las
  siguientes reproducciones son instantáneas. Si falta `ffmpeg`, SYN muestra
  un aviso con el comando de instalación en lugar de fallar en silencio.
- Las carátulas y etiquetas de M4A/Opus se siguen leyendo con Mutagen, y
  MPRIS anuncia los tipos `audio/mp4`, `audio/x-m4a` y `audio/opus`.
- Los instaladores de Arch/CachyOS, Fedora y Debian/Ubuntu instalan `ffmpeg`
  como dependencia opcional.

## 1.4.2 — 2026-11-20

### Nuevas funciones
- **Icono propio**: `assets/icon-syn.svg` (vectorial) y sus versiones PNG de
  16 a 512 px. El `.desktop` ya usa `Icon=syn`, así que SYN deja de aparecer con
  el icono genérico de reproductor en el menú y en el dock.
- **Transparencia con blur en niri**: nuevo `setup-niri.sh` que instala la
  regla de ventana de SYN, activa `background_opacity 0.75` en Kitty y valida
  la configuración con `niri validate`. En niri 26.04+ el desenfoque lo hace el
  compositor con `background-effect { blur true }`; antes no existía y la
  ventana solo podía ser translúcida.

### Correcciones
- La regla de niri para SYN ya no se queda sin instalar: se incluye
  explícitamente desde `config.kdl`.

## 1.4.1 — 2026-11-19

### Correcciones
- **Canciones sin letra aunque LRCLIB la tuviera**: la búsqueda descartaba las
  descargas de YouTube cuyo artista es el nombre del canal, las que llevan
  varios artistas en la etiqueta («Maroon 5, Wiz Khalifa») o las que traen el
  artista dentro del título («COQUETA - Fuerza Regida»). Ahora los artistas se
  separan bien, el título se prueba entero y por partes y, si hace falta, se
  deduce el artista del propio título. En una biblioteca de prueba se pasa de
  10 a 15 canciones con letra.
- Los títulos marcados como instrumentales muestran «Canción instrumental» en
  vez de «no hay letra disponible».
- Si LRCLIB limita las peticiones (HTTP 429), se reintenta una vez tras una
  espera corta en lugar de darse por vencido.

### Mejoras
- El volumen arranca al **100 %** (antes 82 %). Con `u` y `y` se baja o sube
  de 5 en 5, y `m` sigue silenciando.

## 1.4.0 — 2026-11-19

### Nuevas funciones
- **Letras sincronizadas**: si LRCLIB tiene la letra con tiempos, el panel
  resalta la línea que está sonando, deja las anteriores y las siguientes en
  tonos apagados y se desplaza solo. Si la duración de la versión de LRCLIB no
  coincide con la que suena (slowed, sped up, otra edición), se muestra la
  letra sin tiempos: mejor sin resaltar que desincronizada.
- **Búsqueda global** (tecla `/`): filtra toda la biblioteca por título,
  artista, álbum o carpeta, sin distinguir mayúsculas ni acentos. Los
  resultados se ordenan por coincidencia (primero las que empiezan por lo
  escrito) y `Esc` vuelve a la carpeta anterior.
- Al buscar, el logo se oculta para dejar más sitio a la lista y las pestañas
  de carpeta desaparecen, porque los resultados pueden venir de cualquiera.
- `Ctrl+F` abre la búsqueda igual que `/`, por si la distribución del teclado
  no envía la barra.

### Correcciones
- La tecla `/` no abría la búsqueda en teclados donde `/` se escribe con
  `Mayús+7` (español, alemán…) si la terminal usa el protocolo de teclado de
  Kitty: la pulsación llegaba como `shift+7` y el atajo no se reconocía. Ahora
  se aceptan todas las variantes y `Ctrl+F` funciona siempre como alternativa.

### Mejoras
- El pie de ayuda se reparte en dos líneas fijas, así no queda una palabra
  suelta ni se corta al añadir atajos.
- Reproducir una pista encontrada por la búsqueda ya avanza por **su** carpeta
  real (antes se habría quedado anclada a la carpeta visible).
- Las letras se guardan en caché y las búsquedas a LRCLIB fallan en silencio
  si no hay red, así que nunca bloquean la reproducción.

## 1.3.0 — 2026-11-16

### Nuevas funciones
- **Instalador para Debian y Ubuntu** (`install-debian.sh`): detecta la versión
  de la distro, comprueba que Python sea 3.11 o superior, instala lo que falte
  con `apt`, crea el entorno virtual y verifica al final que SYN arranca.
  Probado en Debian 13, Debian 12, Ubuntu 24.04 y Ubuntu 22.04.
- Opciones `--sin-kitty` (si ya usas otra terminal) y `--sin-apt` (si gestionas
  los paquetes a mano).
- Si falta un paquete opcional en tu versión de la distro, avisa y continúa en
  vez de abortar.

### Correcciones
- `textual-image` se pedía en `>=0.14`, que exige Python 3.12; en Debian 12 y
  Ubuntu 22.04 (Python 3.11) la instalación fallaba. Ahora el rango es
  `>=0.12,<1` y pip elige la versión adecuada para cada Python.
- `install.sh` delega en el instalador de Debian/Ubuntu cuando detecta `apt`,
  para no mantener dos rutas distintas.

### Mejoras
- El acceso directo `.desktop` incluye `StartupWMClass=syn`, así el dock y la
  Dynamic Island asocian la ventana con la aplicación.
- README: sección de Debian/Ubuntu con tabla de versiones probadas.

## 1.2.0 — 2026-11-16

### Nuevas funciones
- **MPRIS2**: SYN publica su estado en D-Bus como
  `org.mpris.MediaPlayer2.syn`. La Dynamic Island de KDE, el applet de medios de
  Plasma, las teclas multimedia y `playerctl` detectan la canción, el artista,
  la carátula y el progreso.
- Los controles externos funcionan: reproducir/pausar, siguiente, anterior,
  parar y cambiar el volumen desde la isla o el escritorio.

### Mejoras
- La posición se interpola con el reloj para que la barra de progreso de la isla
  avance suave aunque SYN solo la actualice una vez por segundo.
- La carátula se guarda en caché (`~/.cache/syn/covers`) y se publica como
  `mpris:artUrl`.
- La carátula está disponible desde el primer instante: se extrae en milisegundos
  y las carpetas se precalientan en segundo plano, así la isla no espera su
  búsqueda en iTunes (1 s) ni muestra una portada distinta.
- Si no hay sesión D-Bus o falta `jeepney`, MPRIS se desactiva en silencio.

## 1.1.0 — 2026-11-16

### Nuevas funciones
- **Letras de canciones** con la tecla `l`: se obtienen de LRCLIB y se muestran
  centradas en un panel con scroll. Si no hay conexión o no existe la letra, se
  indica sin interrumpir la reproducción.
- **Pestañas por carpeta**: cada subcarpeta de `~/Musica` aparece como una
  pestaña independiente. Se cambia con `←` / `→` y cada pestaña muestra solo sus
  pistas y su contador.
- **Transparencia** mejorada con la tecla `t`: ahora afecta también al panel de
  letras, manteniendo el fondo del terminal.

### Mejoras
- La reproducción continúa en su carpeta original al cambiar de pestaña y el
  avance automático sigue dentro de esa carpeta.
- La búsqueda de letras se hace en segundo plano, sin bloquear la interfaz.
- Los títulos con corchetes ya no se interpretan como estilos de Rich.
- Documentación de controles actualizada en el README.

## 1.0.0

- Primera versión publicada.
