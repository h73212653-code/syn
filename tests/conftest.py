"""Fixtures compartidas de las pruebas de SYN.

Reglas del proyecto (ver CONTRIBUTING.md):

* Sin red: toda consulta HTTP se hace con dobles de prueba.
* Sin audio real: el backend por defecto en pruebas es ``DummyBackend``.
* Sin tocar la configuración del usuario: cada prueba trabaja sobre
  ``tmp_path`` y limpia las variables de entorno de SYN.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from syn import config as config_module
from syn.config import Config
from syn.library import AUDIO_EXTENSIONS


@pytest.fixture(autouse=True)
def isolated_env(tmp_path, monkeypatch):
    """Aísla cada prueba del entorno real del usuario."""
    for name in (
        "SYN_CONFIG",
        "SYN_PROFILE",
        "SYN_MUSIC_DIR",
        "SYN_GAME_MODE",
        "SYN_NO_COVERS",
        "SYN_AUDIO_BACKEND",
        "SYN_NO_MPRIS",
        "SYN_NO_LYRICS",
        "SYN_OFFLINE",
        "SYN_FFMPEG",
        "SYN_TRANSCODE_DIR",
        "XDG_MUSIC_DIR",
        "KITTY_WINDOW_ID",
        "COLORTERM",
        "TERM_PROGRAM",
    ):
        monkeypatch.delenv(name, raising=False)

    # Cachés y configuración de usuario fuera del equipo real.
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))

    # El config.toml del repositorio no debe interferir con las pruebas.
    monkeypatch.setattr(config_module, "PROJECT_CONFIG", tmp_path / "no-existe.toml")


@pytest.fixture
def user_config(tmp_path, monkeypatch) -> Path:
    """Ruta de un archivo de configuración de usuario inexistente."""
    path = tmp_path / "config" / "syn" / "config.toml"
    monkeypatch.setenv("SYN_CONFIG", str(path))
    return path


@pytest.fixture
def music_library(tmp_path) -> Path:
    """Biblioteca pequeña y determinista para pruebas de escaneo.

    Estructura creada::

        <raíz>/
            suelta1.mp3, suelta2.flac        → sección de la propia raíz
            Alpha/cancion.mp3, nota.txt      → sección «Alpha»
            Beta/sub/otra.ogg                → sección «Beta» (recursiva)
            .oculta/ignorado.mp3             → ignorada (carpeta oculta)
            .archivo-oculto.mp3              → ignorada (archivo oculto)
    """
    root = tmp_path / "Musica"
    (root / "Alpha").mkdir(parents=True)
    (root / "Beta" / "sub").mkdir(parents=True)
    (root / ".oculta").mkdir()

    (root / "suelta1.mp3").write_bytes(b"")
    (root / "suelta2.flac").write_bytes(b"")
    (root / "Alpha" / "cancion.mp3").write_bytes(b"")
    (root / "Alpha" / "nota.txt").write_bytes(b"")
    (root / "Beta" / "sub" / "otra.ogg").write_bytes(b"")
    (root / ".oculta" / "ignorado.mp3").write_bytes(b"")
    (root / ".archivo-oculto.mp3").write_bytes(b"")
    return root


@pytest.fixture
def make_config():
    """Construye :class:`Config` de pruebas con valores seguros."""

    def _make(tmp_path: Path, **overrides) -> Config:
        base = {
            "music_dir": tmp_path / "Musica",
            "covers": False,
            "game_mode": True,  # sin trabajo de imágenes en pruebas de UI
            "mpris": False,
            "lyrics": False,
            "audio_backend": "dummy",
        }
        base.update(overrides)
        base.setdefault("music_dir", tmp_path / "Musica")
        return Config(**base)

    return _make


__all__ = [
    "AUDIO_EXTENSIONS",
    "isolated_env",
    "make_config",
    "music_library",
    "user_config",
]
