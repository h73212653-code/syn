"""Configuración de SYN.

Capas de prioridad (de menor a mayor):

1. ``config.toml`` del proyecto (valores incluidos con el repositorio).
2. Configuración del usuario (``~/.config/syn/config.toml``, o ``SYN_CONFIG``).
3. Perfil activo (``[profile.<nombre>]``), elegido con ``--profile``,
   ``SYN_PROFILE`` o automáticamente (terminal Kitty / distribución).
4. Variables de entorno (``SYN_MUSIC_DIR``, ``SYN_GAME_MODE``, …).
5. Argumentos de la línea de comandos.

Las claves desconocidas y los tipos incorrectos se denuncian con mensajes
claros que indican archivo, clave y valor esperado.
"""

from __future__ import annotations

import argparse
import os
import tomllib
from collections.abc import Sequence
from dataclasses import dataclass, field
from difflib import get_close_matches
from pathlib import Path
from typing import Any

from . import __version__ as APP_VERSION
from .library import AUDIO_EXTENSIONS

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROJECT_CONFIG = PROJECT_ROOT / "config.toml"

#: Claves que acepta la configuración, con el tipo esperado.
VALID_KEYS: dict[str, str] = {
    "music_dir": "texto (ruta)",
    "recursive": "true/false",
    "theme_index": "número >= 0",
    "game_mode": "true/false",
    "covers": "true/false",
    "volume": "número entre 0.0 y 1.0",
    "mpris": "true/false",
    "lyrics": "true/false",
    "audio_backend": '"auto", "pygame" o "dummy"',
    "offline": "true/false",
}

AUDIO_BACKENDS = ("auto", "pygame", "dummy")


class ConfigError(RuntimeError):
    """Configuración inválida, con un mensaje apto para el usuario."""


def _user_config_path() -> Path:
    """Ruta del archivo de configuración del usuario."""
    override = os.environ.get("SYN_CONFIG")
    if override:
        return Path(override).expanduser()

    config_home = Path(os.environ.get("XDG_CONFIG_HOME", "~/.config")).expanduser()
    return config_home / "syn" / "config.toml"


def _read_toml(path: Path) -> dict[str, Any]:
    """Lee un archivo TOML; informa con precisión si es inválido."""
    if not path.is_file():
        return {}
    try:
        with path.open("rb") as file:
            data = tomllib.load(file)
    except tomllib.TOMLDecodeError as exc:
        detail = getattr(exc, "msg", str(exc))
        raise ConfigError(f"{path}: TOML inválido: {detail}") from exc
    except OSError as exc:
        raise ConfigError(f"{path}: no se puede leer: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError(f"{path}: se esperaba una tabla TOML en la raíz.")
    return data


def _default_music_dir() -> Path:
    """Elige una carpeta de música por defecta.

    Ordina: ``$XDG_MUSIC_DIR``, ``~/Música``, ``~/Musica`` y ``~/Music``. Se
    prefiere la primera que contenga audio; si ninguna contiene, la primera
    que exista o, en último caso, ``~/Música``.
    """
    candidates: list[Path] = []
    xdg = os.environ.get("XDG_MUSIC_DIR")
    if xdg:
        candidates.append(Path(xdg).expanduser())
    candidates.extend(
        [Path.home() / "Música", Path.home() / "Musica", Path.home() / "Music"]
    )

    first_existing: Path | None = None
    for candidate in candidates:
        if not candidate.is_dir():
            continue
        if first_existing is None:
            first_existing = candidate
        try:
            if any(
                item.is_file() and item.suffix.lower() in AUDIO_EXTENSIONS
                for item in candidate.rglob("*")
            ):
                return candidate
        except OSError:
            continue

    return first_existing or candidates[-1]


def _detect_distro_profiles() -> list[str]:
    """Nombres de perfil candidatos según /etc/os-release."""
    release = Path("/etc/os-release")
    if not release.is_file():
        return []
    try:
        text = release.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []

    names: list[str] = []
    for line in text.splitlines():
        key, _, value = line.partition("=")
        value = value.strip().strip('"')
        if key == "ID" and value:
            names.append(value.casefold())
        elif key == "ID_LIKE" and value:
            names.extend(part.casefold() for part in value.split())
    return names


def _select_profile(
    profiles: dict[str, dict[str, Any]],
    requested: str | None,
) -> str | None:
    """Devuelve el nombre del perfil a aplicar, o None si no hay ninguno."""
    if requested is not None:
        if requested not in profiles:
            available = ", ".join(sorted(profiles)) or "ninguno"
            raise ConfigError(
                f"Perfil «{requested}» no existe. Perfiles disponibles: {available}."
            )
        return requested

    env_profile = os.environ.get("SYN_PROFILE", "").strip()
    if env_profile:
        return _select_profile(profiles, env_profile)

    candidates: list[str] = []
    if os.environ.get("KITTY_WINDOW_ID"):
        candidates.append("kitty")
    candidates.extend(_detect_distro_profiles())
    for candidate in candidates:
        if candidate in profiles:
            return candidate
    return None


def _validate_section(source: str, section: str, data: dict[str, Any]) -> None:
    """Comprueba claves desconocidas y tipos dentro de una tabla."""
    label = f"[{section}]" if section else "la raíz"
    for key, value in data.items():
        if key not in VALID_KEYS:
            suggestion = get_close_matches(key, VALID_KEYS, n=1)
            hint = f" ¿querías decir «{suggestion[0]}»?" if suggestion else ""
            where = f"{source}: " if source else ""
            raise ConfigError(
                f"{where}clave desconocida «{key}» en {label}.{hint} "
                f"Claves válidas: {', '.join(sorted(VALID_KEYS))}."
            )

        if key == "music_dir" and not isinstance(value, str):
            raise ConfigError(
                f"{source}: «music_dir» debe ser un texto (ruta), "
                f"no {type(value).__name__}."
            )
        boolean_keys = {
            "recursive",
            "game_mode",
            "covers",
            "mpris",
            "lyrics",
            "offline",
        }
        if key in boolean_keys and not isinstance(value, bool):
            raise ConfigError(f"{source}: «{key}» debe ser true o false, no {value!r}.")
        if key == "theme_index" and (
            not isinstance(value, int) or isinstance(value, bool) or value < 0
        ):
            raise ConfigError(
                f"{source}: «theme_index» debe ser un número entero >= 0, no {value!r}."
            )
        if key == "volume" and (
            isinstance(value, bool) or not isinstance(value, (int, float))
        ):
            raise ConfigError(
                f"{source}: «volume» debe ser un número entre 0.0 y 1.0, no {value!r}."
            )
        if key == "volume" and not 0.0 <= float(value) <= 1.0:
            raise ConfigError(
                f"{source}: «volume» debe estar entre 0.0 y 1.0, no {value!r}."
            )
        if key == "audio_backend" and (
            not isinstance(value, str) or value.casefold() not in AUDIO_BACKENDS
        ):
            raise ConfigError(
                f"{source}: «audio_backend» debe ser uno de "
                f"{', '.join(repr(b) for b in AUDIO_BACKENDS)}, no {value!r}."
            )


def _truthy(value: object) -> bool:
    return str(value).strip().casefold() in {"1", "true", "yes", "on", "si", "sí"}


@dataclass(frozen=True, slots=True)
class Config:
    """Configuración efectiva del reproductor."""

    music_dir: Path
    recursive: bool = True
    theme_index: int = 0
    game_mode: bool = False
    covers: bool = True
    volume: float = 1.0
    mpris: bool = True
    lyrics: bool = True
    audio_backend: str = "auto"
    offline: bool = False
    #: Solo informativos (para --check-config y diagnóstico).
    sources: tuple[Path, ...] = field(default=())
    profile: str | None = None

    @property
    def lyrics_enabled(self) -> bool:
        """True si se permite consultar letras por Internet."""
        return self.lyrics and not self.offline


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="syn",
        description="SYN · reproductor de música local para terminal.",
    )
    parser.add_argument(
        "--music-dir",
        metavar="RUTA",
        type=Path,
        help="Carpeta de música (por defecto: ~/Música).",
    )
    parser.add_argument(
        "--no-recursive",
        action="store_true",
        help="No buscar dentro de las subcarpetas.",
    )
    parser.add_argument(
        "--game-mode",
        action="store_true",
        help="Arranca en modo ligero: sin carátulas, logo, animaciones ni letras.",
    )
    parser.add_argument(
        "--no-covers",
        action="store_true",
        help="No carga carátulas (mantiene el resto de la interfaz normal).",
    )
    parser.add_argument(
        "--audio-backend",
        choices=AUDIO_BACKENDS,
        default=None,
        help=(
            "Motor de audio: «auto»/«pygame» (SDL real) o «dummy» "
            "(silencioso, para pruebas)."
        ),
    )
    parser.add_argument(
        "--profile",
        metavar="NOMBRE",
        default=None,
        help="Perfil de configuración [profile.NOMBRE] a aplicar.",
    )
    parser.add_argument(
        "--check-config",
        action="store_true",
        help="Valida la configuración, la muestra y sale sin abrir la interfaz.",
    )
    parser.add_argument(
        "--doctor",
        action="store_true",
        help=(
            "Diagnostica el entorno (Python, audio, FFmpeg, terminal, "
            "D-Bus, dependencias) con soluciones concretas y sale."
        ),
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"SYN {APP_VERSION}",
    )
    return parser


def load_config(argv: Sequence[str] | None = None) -> Config:
    """Carga y combina configuración, entorno, perfiles y argumentos CLI."""
    parser = _build_parser()
    args = parser.parse_args(argv)

    project_data = _read_toml(PROJECT_CONFIG)
    user_path = _user_config_path()
    user_data = _read_toml(user_path)

    profiles: dict[str, dict[str, Any]] = {}
    sources = (("config.toml", project_data), (str(user_path), user_data))
    for source_name, data in sources:
        table = data.pop("profile", None)
        if isinstance(table, dict):
            for profile_name, profile_values in table.items():
                if not isinstance(profile_values, dict):
                    raise ConfigError(
                        f"{source_name}: [profile.{profile_name}] debe ser una tabla."
                    )
                profiles.setdefault(profile_name, {}).update(profile_values)

    _validate_section("config.toml", "", {k: v for k, v in project_data.items()})
    _validate_section(str(user_path), "", user_data)
    for profile_name, profile_values in profiles.items():
        _validate_section(f"[profile.{profile_name}]", "profile", profile_values)

    values: dict[str, Any] = {}
    values.update(project_data)
    values.update(user_data)

    profile_name = _select_profile(profiles, args.profile)
    if profile_name:
        values.update(profiles[profile_name])

    loaded_sources: list[Path] = []
    if PROJECT_CONFIG.is_file():
        loaded_sources.append(PROJECT_CONFIG)
    if user_path.is_file():
        loaded_sources.append(user_path)

    # Entorno y CLI tienen la última palabra.
    raw_dir: Any = os.environ.get("SYN_MUSIC_DIR") or values.get("music_dir")
    if args.music_dir is not None:
        music_dir = args.music_dir.expanduser()
    elif raw_dir:
        music_dir = Path(str(raw_dir)).expanduser()
    else:
        music_dir = _default_music_dir()

    recursive = bool(values.get("recursive", True))
    theme_index = int(values.get("theme_index", 0))
    game_mode = _truthy(values.get("game_mode", False)) or _truthy(
        os.environ.get("SYN_GAME_MODE", "")
    )
    covers = _truthy(values.get("covers", True)) and not _truthy(
        os.environ.get("SYN_NO_COVERS", "")
    )
    volume = float(values.get("volume", 1.0))
    mpris = bool(values.get("mpris", True)) and not _truthy(
        os.environ.get("SYN_NO_MPRIS", "")
    )
    lyrics = bool(values.get("lyrics", True)) and not _truthy(
        os.environ.get("SYN_NO_LYRICS", "")
    )
    offline = bool(values.get("offline", False)) or _truthy(
        os.environ.get("SYN_OFFLINE", "")
    )
    audio_backend = str(values.get("audio_backend", "auto")).casefold()
    env_backend = os.environ.get("SYN_AUDIO_BACKEND", "").strip().casefold()
    if env_backend:
        if env_backend not in AUDIO_BACKENDS:
            raise ConfigError(
                "SYN_AUDIO_BACKEND debe ser uno de "
                f"{', '.join(repr(b) for b in AUDIO_BACKENDS)}, no {env_backend!r}."
            )
        audio_backend = env_backend

    if args.no_recursive:
        recursive = False
    if args.game_mode:
        game_mode = True
    if args.no_covers:
        covers = False
    if args.audio_backend:
        audio_backend = args.audio_backend

    return Config(
        music_dir=music_dir,
        recursive=recursive,
        theme_index=theme_index,
        game_mode=game_mode,
        covers=covers,
        volume=volume,
        mpris=mpris,
        lyrics=lyrics,
        audio_backend=audio_backend,
        offline=offline,
        sources=tuple(loaded_sources),
        profile=profile_name,
    )


def describe_config(config: Config) -> str:
    """Texto legible de la configuración resuelta (para --check-config)."""
    lines = [
        "Configuración de SYN — válida",
        f"  versión:        {APP_VERSION}",
        f"  music_dir:      {config.music_dir}",
        f"  recursive:      {config.recursive}",
        f"  theme_index:    {config.theme_index}",
        f"  game_mode:      {config.game_mode}",
        f"  covers:         {config.covers}",
        f"  volume:         {config.volume}",
        f"  mpris:          {config.mpris}",
        f"  lyrics:         {config.lyrics_enabled}",
        f"  offline:        {config.offline}",
        f"  audio_backend:  {config.audio_backend}",
        f"  perfil:         {config.profile or '(ninguno)'}",
    ]
    if config.sources:
        lines.append("  archivos:")
        lines.extend(f"    - {path}" for path in config.sources)
    else:
        lines.append("  archivos: (ninguno; se usan los valores por defecto)")
    return "\n".join(lines)


def check_config(argv: Sequence[str] | None = None) -> int:
    """Valida la configuración y la imprime. Devuelve el código de salida."""
    try:
        config = load_config(argv)
    except ConfigError as exc:
        print(f"error de configuración: {exc}", flush=True)
        return 1
    print(describe_config(config), flush=True)
    return 0
