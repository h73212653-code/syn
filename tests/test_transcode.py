"""Pruebas de la transcodificación M4A→FLAC (:mod:`syn.transcode`).

``ffmpeg`` nunca se ejecuta de verdad: ``subprocess.run`` se sustituye por
un doble que crea el archivo esperado. La caché apunta a ``tmp_path``.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from syn import transcode
from syn.transcode import (
    TranscodeError,
    cache_directory,
    ffmpeg_binary,
    needs_transcode,
    transcode_to_flac,
)


@pytest.fixture(autouse=True)
def cache_tmp(tmp_path, monkeypatch):
    monkeypatch.setenv("SYN_TRANSCODE_DIR", str(tmp_path / "transcode"))
    monkeypatch.setenv("SYN_FFMPEG", "ffmpeg-falso")


@pytest.fixture
def m4a(tmp_path):
    archivo = tmp_path / "cancion.m4a"
    archivo.write_bytes(b"audio")
    return archivo


# ------------------------------------------------------------------ helpers
def test_needs_transcode():
    assert needs_transcode(Path("/x/cancion.m4a"))
    assert needs_transcode(Path("/x/cancion.M4A"))
    assert not needs_transcode(Path("/x/cancion.mp3"))
    assert not needs_transcode(Path("/x/cancion.flac"))


def test_ffmpeg_binary_respeta_override():
    assert ffmpeg_binary() == "ffmpeg-falso"


def test_ffmpeg_binary_sin_override(monkeypatch):
    monkeypatch.delenv("SYN_FFMPEG", raising=False)
    monkeypatch.setattr(transcode.shutil, "which", lambda name: "/usr/bin/ffmpeg")
    assert ffmpeg_binary() == "/usr/bin/ffmpeg"


def test_cache_directory_xdg(tmp_path, monkeypatch):
    monkeypatch.delenv("SYN_TRANSCODE_DIR", raising=False)
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    assert cache_directory() == tmp_path / "cache" / "syn" / "transcode"


# ------------------------------------------------------------------ transcode
def _finge_ffmpeg_exitoso(monkeypatch, stdout_stderr: bytes = b""):
    """``subprocess.run`` que escribe el .part final y sale con código 0."""

    def fake_run(command, **kwargs):
        destino = Path(command[-1])
        destino.write_bytes(b"FLAC-falso")
        return subprocess.CompletedProcess(command, 0, b"", stdout_stderr)

    monkeypatch.setattr(transcode.subprocess, "run", fake_run)


def test_transcode_crea_la_caché(m4a, monkeypatch):
    _finge_ffmpeg_exitoso(monkeypatch)
    destino = transcode_to_flac(m4a)
    assert destino.is_file()
    assert destino.suffix == ".flac"
    assert destino.read_bytes() == b"FLAC-falso"


def test_transcode_usa_la_caché(m4a, monkeypatch):
    _finge_ffmpeg_exitoso(monkeypatch)
    primero = transcode_to_flac(m4a)

    def no_deberia_llamarse(*args, **kwargs):
        raise AssertionError("ffmpeg no debería ejecutarse dos veces")

    monkeypatch.setattr(transcode.subprocess, "run", no_deberia_llamarse)
    segundo = transcode_to_flac(m4a)
    assert primero == segundo


def test_transcode_sin_ffmpeg(m4a, monkeypatch):
    monkeypatch.delenv("SYN_FFMPEG", raising=False)
    monkeypatch.setattr(transcode.shutil, "which", lambda name: None)
    with pytest.raises(TranscodeError, match="ffmpeg"):
        transcode_to_flac(m4a)


def test_transcode_falla_con_detalle(m4a, monkeypatch):
    def fake_run(command, **kwargs):
        return subprocess.CompletedProcess(
            command, 1, b"", b"error: codec no soportado\n"
        )

    monkeypatch.setattr(transcode.subprocess, "run", fake_run)
    with pytest.raises(TranscodeError, match="codec no soportado"):
        transcode_to_flac(m4a)


def test_transcode_timeout(m4a, monkeypatch):
    def fake_run(command, **kwargs):
        raise subprocess.TimeoutExpired(command, 300)

    monkeypatch.setattr(transcode.subprocess, "run", fake_run)
    with pytest.raises(TranscodeError, match="tardó demasiado"):
        transcode_to_flac(m4a)
    # El archivo temporal no debe quedar tirado.
    assert list(cache_directory().glob("*.part")) == []


def test_transcode_error_de_sistema(m4a, monkeypatch):
    def fake_run(command, **kwargs):
        raise OSError("permiso denegado")

    monkeypatch.setattr(transcode.subprocess, "run", fake_run)
    with pytest.raises(TranscodeError, match="permiso denegado"):
        transcode_to_flac(m4a)


def test_poda_de_la_caché(m4a, monkeypatch, tmp_path):
    _finge_ffmpeg_exitoso(monkeypatch)
    monkeypatch.setattr(transcode, "_MAX_CACHE_FILES", 3)

    directorio = cache_directory()
    directorio.mkdir(parents=True, exist_ok=True)
    import os

    for indice in range(6):
        archivo = directorio / f"viejo{indice}.flac"
        archivo.write_bytes(b"x")
        os.utime(archivo, (indice, indice))  # mtimes crecientes

    transcode_to_flac(m4a)
    flac = sorted(directorio.glob("*.flac"))
    assert len(flac) <= 4  # como mucho 3 viejas + la nueva


def test_poda_por_tamano(monkeypatch, tmp_path):
    directorio = tmp_path / "poda"
    directorio.mkdir()
    for indice in range(3):
        (directorio / f"g{indice}.flac").write_bytes(b"y" * 1000)
    monkeypatch.setattr(transcode, "_MAX_CACHE_BYTES", 2500)
    transcode._prune_cache(directorio)
    assert len(list(directorio.glob("*.flac"))) <= 2
