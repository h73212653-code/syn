# Guía honesta y opcional: descarga de música

SYN **no descarga nada**. Es un reproductor de música local. Esta guía existe porque muchos usuarios quieren escuchar contenido descargado, pero deja claro qué es responsabilidad de cada uno.

## Aviso legal

- Descargar contenido de YouTube **puede infringir sus términos de servicio** y los derechos de autor de los titulares.
- **El usuario es el único responsable** de lo que descarga.
- Usa estas herramientas **solo para contenido propio, con licencia libre o para el que tengas permiso** explícito del titular.
- SYN no descarga música ni recomienda contenidos concretos; no afiliamos ninguna canción, canal ni herramienta.

Si tienes dudas sobre si puedes descargar algo, la respuesta segura es: no lo descargues.

## yt-dlp: herramienta externa opcional

[yt-dlp](https://github.com/yt-dlp/yt-dlp) es una herramienta **externa y opcional**: no viene con SYN ni se instala con él.

### Instalación según tu distribución

```bash
# Arch Linux / CachyOS
pacman -S yt-dlp

# Fedora
dnf install yt-dlp

# Debian / Ubuntu
apt install yt-dlp

# Alternativa universal (si tu distro no lo empaqueta o quieres la última versión)
pipx install yt-dlp
```

### Ejemplo básico: solo audio a ~/Música

```bash
yt-dlp -x --audio-format mp3 -o "%(title)s.%(ext)s" ~/Música "URL_DEL_VIDEO"
```

Después, apunta SYN a ese directorio (`music_dir` en la configuración, `--music-dir` o `SYN_MUSIC_DIR`) y reproduce tu biblioteca con normalidad.

## Entorno JavaScript (Deno)

Algunas versiones de yt-dlp necesitan un runtime de JavaScript para poder descifrar los flujos de YouTube.

- Instala Deno **solo si yt-dlp lo pide explícitamente** en el error.
- El instalador oficial es:

  ```bash
  curl -fsSL https://deno.land/install.sh | sh
  ```

  Antes de ejecutarlo, revisa el script: descárgalo y léelo, por ejemplo:

  ```bash
  curl -fsSL https://deno.land/install.sh -o /tmp/deno-install.sh
  less /tmp/deno-install.sh
  # y solo si todo es correcto:
  sh /tmp/deno-install.sh
  ```

- Verifica la instalación con:

  ```bash
  deno --version
  ```

**Sin Deno también funciona en muchos casos.** YouTube cambia sus mecanismos con frecuencia; prueba primero sin instalar nada y añade Deno únicamente cuando yt-dlp lo exija.

## synget (proyecto separado)

El mismo autor mantiene [synget](https://github.com/h73212653-code/synget), un proyecto **separado** de SYN orientado a la descarga de música. Es opcional: SYN funciona perfectamente sin synget y sin ninguna herramienta de descarga. Aplica el mismo aviso legal de arriba: úsalo solo con contenido propio, libre o autorizado.
