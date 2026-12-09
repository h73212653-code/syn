"""Diagnóstico del entorno para ``syn --doctor``.

Las comprobaciones son inyectables (entorno, ``which``, rutas, módulos y
versión de Python), de modo que las pruebas simulan la ausencia de FFmpeg,
D-Bus o servidor de sonido sin tocar la máquina real. Cada problema se
acompaña de una solución concreta: el diagnóstico existe para arreglar
cosas, no solo para enumerar fallos.
"""

from __future__ import annotations

import importlib.util
import os
import shutil
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from . import __version__ as APP_VERSION
from . import capabilities
from .config import Config, ConfigError, load_config

#: Versión mínima de Python (la misma de ``requires-python``).
MIN_PYTHON: tuple[int, int] = (3, 11)

OK = "ok"
WARN = "warning"
FAIL = "fail"

_SYMBOLS = {OK: "✅", WARN: "⚠️", FAIL: "❌"}


@dataclass(frozen=True, slots=True)
class Check:
    """Resultado de un diagnóstico: nombre, estado, detalle y solución."""

    name: str
    status: str
    detail: str
    fix: str = ""

    @property
    def failed(self) -> bool:
        return self.status == FAIL


def run_checks(
    config: Config,
    *,
    env: Mapping[str, str] | None = None,
    which: Callable[[str], str | None] | None = None,
    path_exists: Callable[[str], bool] | None = None,
    module_available: Callable[[str], bool] | None = None,
    version_info: Sequence[int] | None = None,
    uid: int | None = None,
) -> list[Check]:
    """Ejecuta todas las comprobaciones y devuelve los checks en orden."""
    environment: Mapping[str, str] = os.environ if env is None else env
    find = shutil.which if which is None else which
    exists = os.path.exists if path_exists is None else path_exists
    importable = (
        _default_module_available if module_available is None else module_available
    )
    pyver: Sequence[int] = (
        version_info if version_info is not None else sys.version_info[:3]
    )
    user_id = os.getuid() if uid is None else uid

    checks = [
        _check_python(pyver),
        _check_audio_engine(importable),
        _check_sound_server(environment, exists, user_id),
        _check_ffmpeg(environment, find, exists),
        _check_terminal(config, environment),
        _check_dbus(config, environment, exists, user_id),
        _check_music_dir(config),
    ]
    checks.extend(_check_optional_deps(config, importable))
    return checks


def render_report(checks: Sequence[Check]) -> str:
    """Informe legible para la terminal, con soluciones bajo cada aviso."""
    width = max((len(check.name) for check in checks), default=0)
    lines = [f"SYN {APP_VERSION} — diagnóstico del entorno", ""]
    for check in checks:
        lines.append(
            f"  {_SYMBOLS[check.status]} {check.name:<{width}}  {check.detail}"
        )
        if check.fix:
            lines.append(f"      ↳ solución: {check.fix}")
    ok = sum(1 for c in checks if c.status == OK)
    warn = sum(1 for c in checks if c.status == WARN)
    fail = sum(1 for c in checks if c.status == FAIL)
    lines.append("")
    lines.append(f"Resumen: {ok} ok · {warn} avisos · {fail} errores")
    if fail:
        lines.append("SYN no puede funcionar del todo hasta arreglar los errores.")
    elif warn:
        lines.append("SYN puede arrancar; algunas funciones quedarán limitadas.")
    else:
        lines.append("Todo parece listo. ¡A disfrutar de la música!")
    return "\n".join(lines)


def run_doctor(argv: Sequence[str] | None = None) -> int:
    """Carga la configuración, diagnostica, imprime y devuelve el código."""
    try:
        config = load_config(argv)
    except ConfigError as exc:
        print(f"error de configuración: {exc}", flush=True)
        return 1
    checks = run_checks(config)
    print(render_report(checks), flush=True)
    return 1 if any(check.failed for check in checks) else 0


# ------------------------------------------------------------- comprobaciones
def _default_module_available(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):  # pragma: no cover
        return False


def _check_python(version_info: Sequence[int]) -> Check:
    got = ".".join(str(part) for part in version_info[:3])
    need = f"{MIN_PYTHON[0]}.{MIN_PYTHON[1]}"
    if tuple(version_info[:2]) >= MIN_PYTHON:
        return Check("Python", OK, f"{got} (requiere ≥ {need})")
    return Check(
        "Python",
        FAIL,
        f"{got} es demasiado antiguo: SYN requiere ≥ {need}",
        f"Instala Python {need} o más nuevo: sudo apt install python3.12 "
        "python3.12-venv (Debian/Ubuntu) · sudo dnf install python3.12 "
        "(Fedora) · sudo pacman -S python (Arch)",
    )


def _check_audio_engine(importable: Callable[[str], bool]) -> Check:
    if importable("pygame"):
        return Check("Motor de audio", OK, "pygame-ce (SDL) detectado")
    return Check(
        "Motor de audio",
        FAIL,
        "pygame-ce no está instalado: no habrá reproducción real",
        "pip install pygame-ce  (o reinstala SYN con pip install 'syn-tui[all]')",
    )


def _check_sound_server(
    env: Mapping[str, str], exists: Callable[[str], bool], uid: int
) -> Check:
    pulse = env.get("PULSE_SERVER")
    if pulse:
        return Check("Servidor de sonido", OK, f"PipeWire/PulseAudio ({pulse})")
    runtime = f"/run/user/{uid}"
    for socket_name, label in (
        ("pulse/native", "PulseAudio/PipeWire"),
        ("pipewire-0", "PipeWire"),
    ):
        if exists(f"{runtime}/{socket_name}"):
            return Check("Servidor de sonido", OK, f"socket de {label} detectado")
    if exists("/dev/snd"):
        return Check("Servidor de sonido", OK, "dispositivos ALSA en /dev/snd")
    return Check(
        "Servidor de sonido",
        WARN,
        "no se detectó PipeWire, PulseAudio ni dispositivos ALSA",
        "Activa PipeWire con compatibilidad PulseAudio: "
        "systemctl --user enable --now pipewire pipewire-pulse · "
        "revisa el volumen y que tu usuario pueda acceder al audio",
    )


def _check_ffmpeg(
    env: Mapping[str, str],
    find: Callable[[str], str | None],
    exists: Callable[[str], bool],
) -> Check:
    override = env.get("SYN_FFMPEG")
    if override:
        if exists(override):
            return Check("FFmpeg", OK, f"binario forjado con SYN_FFMPEG: {override}")
        return Check(
            "FFmpeg",
            WARN,
            f"SYN_FFMPEG apunta a una ruta que no existe: {override}",
            "Quita SYN_FFMPEG o corrige la ruta. Sin FFmpeg no suenan "
            "los M4A/AAC (el resto funciona)",
        )
    if find("ffmpeg"):
        return Check("FFmpeg", OK, "en el PATH: decodificación M4A/AAC disponible")
    return Check(
        "FFmpeg",
        WARN,
        "no se encontró FFmpeg: los M4A/AAC no sonarán",
        "sudo apt install ffmpeg (Debian/Ubuntu) · sudo dnf install ffmpeg "
        "(Fedora) · sudo pacman -S ffmpeg (Arch). El resto de SYN funciona "
        "sin él",
    )


def _check_terminal(config: Config, env: Mapping[str, str]) -> Check:
    term = env.get("TERM", "")
    if term.casefold() in {"", "dumb"}:
        return Check(
            "Terminal",
            WARN,
            f"terminal muy limitada (TERM={term or '(sin definir)'})",
            "Usa una terminal de 256 colores (export TERM=xterm-256color). "
            "SYN degrada con elegancia, pero sin color ni efectos",
        )
    details = [f"TERM={term}"]
    if capabilities.is_kitty(env) or capabilities.is_ghostty(env):
        details.append("Kitty/Ghostty: protocolo gráfico completo (carátulas HD)")
    elif config.covers and not config.game_mode:
        details.append("sin protocolo gráfico: carátulas en bloques/color")
    if env.get("NO_COLOR"):
        details.append("NO_COLOR: colores desactivados a petición")
    elif capabilities.supports_truecolor(env):
        details.append("color verdadero (24 bits)")
    elif "256color" in term.casefold():
        details.append("256 colores")
    else:
        details.append("colores básicos")
    return Check("Terminal", OK, " · ".join(details))


def _check_dbus(
    config: Config,
    env: Mapping[str, str],
    exists: Callable[[str], bool],
    uid: int,
) -> Check:
    if not config.mpris:
        return Check("D-Bus (MPRIS)", OK, "MPRIS desactivado por configuración")
    if env.get("DBUS_SESSION_BUS_ADDRESS") or exists(f"/run/user/{uid}/bus"):
        return Check("D-Bus (MPRIS)", OK, "D-Bus de sesión disponible")
    return Check(
        "D-Bus (MPRIS)",
        WARN,
        "no se detectó D-Bus de sesión: MPRIS se desactivará",
        "SYN funciona sin D-Bus. Para ver SYN en los reproductores del "
        "escritorio, arrancándolo desde una sesión gráfica o instalando "
        "dbus (sudo apt install dbus)",
    )


def _check_music_dir(config: Config) -> Check:
    path: Path = config.music_dir
    if not path.exists():
        return Check(
            "Carpeta de música",
            WARN,
            f"{path} no existe",
            f"créala (mkdir -p {path}) o ajusta music_dir "
            "(config, SYN_MUSIC_DIR o --music-dir)",
        )
    if not path.is_dir():
        return Check(
            "Carpeta de música",
            FAIL,
            f"{path} no es una carpeta",
            "Señala music_dir a una carpeta de música",
        )
    try:
        entries = list(path.iterdir())
    except OSError as exc:
        return Check(
            "Carpeta de música",
            FAIL,
            f"no se puede leer {path}: {exc.strerror}",
            "Revisa los permisos de la carpeta",
        )
    if not entries:
        return Check(
            "Carpeta de música",
            WARN,
            f"{path} está vacía: no hay pistas",
            "Copia música ahí o cambia music_dir",
        )
    return Check("Carpeta de música", OK, f"{path} (legible)")


def _check_optional_deps(
    config: Config, importable: Callable[[str], bool]
) -> list[Check]:
    checks: list[Check] = []
    if config.covers and not config.game_mode:
        missing = [m for m in ("PIL", "textual_image") if not importable(m)]
        if missing:
            checks.append(
                Check(
                    "Carátulas",
                    WARN,
                    f"faltan módulos opcionales: {', '.join(missing)}",
                    "pip install 'syn-tui[covers]'  (sin eso, las carátulas "
                    "se desactivan)",
                )
            )
        else:
            checks.append(Check("Carátulas", OK, "Pillow y textual-image listos"))
    if not importable("pyfiglet"):
        checks.append(
            Check(
                "Logo",
                WARN,
                "pyfiglet no instalado: se usará el banner de reserva",
                "pip install 'syn-tui[logo]'",
            )
        )
    if config.mpris and not importable("jeepney"):
        checks.append(
            Check(
                "MPRIS",
                WARN,
                "jeepney no instalado: la integración de escritorio "
                "se desactivará",
                "pip install 'syn-tui[mpris]'",
            )
        )
    return checks
