# Privacidad

## Resumen

SYN **no tiene telemetría, analíticas ni publicidad**, y no se conecta a ningún servidor propio. Todo el trabajo ocurre en tu equipo.

## La única salida a la red: letras (opcional)

Si `lyrics = true` (el valor por defecto) y pulsas la tecla `l` para ver las letras de la pista actual, SYN consulta <https://lrclib.net> enviando únicamente:

- El artista de la pista.
- El título de la pista.
- La duración de la pista.

La petición se identifica con el User-Agent `syn-tui/1.5.0`. No se envía ninguna otra información.

Puedes desactivar las letras de tres formas equivalentes:

1. `lyrics = false` en la configuración (`~/.config/syn/config.toml`).
2. La variable de entorno `SYN_NO_LYRICS=1`.
3. `SYN_OFFLINE=1` (modo offline): SYN no hace ninguna petición de red en este modo.

## MPRIS: solo D-Bus local

La integración con el escritorio (control de reproducción en el reproductor del entorno de escritorio) usa MPRIS sobre D-Bus, que es comunicación **local**: nunca sale de tu equipo. Se puede desactivar con `mpris = false` o `SYN_NO_MPRIS=1`.

## Almacenamiento local

- La caché de transcodificación (M4A → FLAC) se guarda en `~/.cache/syn/transcode` (o en `$XDG_CACHE_HOME/syn/transcode`). Es local.
- La configuración se guarda en `~/.config/syn/config.toml` (o en la ruta indicada por `SYN_CONFIG`). Es local.

## SYN no descarga música

SYN es un reproductor: no descarga música por sí mismo. Herramientas externas como `yt-dlp` o [synget](https://github.com/h73212653-code/synget) (proyecto separado del mismo autor) solo se usan si tú las ejecutas voluntariamente. Consulta la guía en [docs/youtube.md](docs/youtube.md).

## Actualizaciones

El script `update.sh` usa `git` por HTTPS contra `github.com` para actualizar SYN. Es la única otra conexión, y solo cuando tú lo ejecutas.
