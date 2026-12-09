"""Pruebas del escaneo de biblioteca y lectura de metadatos."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from syn import library
from syn.library import (
    UNKNOWN_ALBUM,
    UNKNOWN_ARTIST,
    Section,
    Track,
    _first_tag,
    _read_track,
    scan_library,
    scan_sections,
)


# ------------------------------------------------------------------ _first_tag
def test_first_tag_normaliza_valores():
    assert _first_tag(None) == ""
    assert _first_tag("hola") == "hola"
    assert _first_tag(["", None, "segundo"]) == "segundo"
    assert _first_tag(["", ""]) == ""
    assert _first_tag(42) == "42"


# ------------------------------------------------------------------ _read_track
def test_read_track_sin_mutagen_usa_el_nombre(tmp_path):
    archivo = tmp_path / "Mi Cancion.mp3"
    archivo.write_bytes(b"")

    def no_hay_mutagen(path, easy=True):
        raise RuntimeError("roto")

    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(library, "MutagenFile", no_hay_mutagen)
    try:
        track = _read_track(archivo)
    finally:
        monkeypatch.undo()

    assert track.title == "Mi Cancion"
    assert track.artist == UNKNOWN_ARTIST
    assert track.album == UNKNOWN_ALBUM
    assert track.duration == 0.0
    assert track.format == "MP3"


def test_read_track_con_metadatos(tmp_path, monkeypatch):
    archivo = tmp_path / "cancion.flac"
    archivo.write_bytes(b"")

    audio = SimpleNamespace(
        tags={"title": ["Título"], "artist": ["Artista"], "album": ["Álbum"]},
        info=SimpleNamespace(length=12.5),
    )
    monkeypatch.setattr(library, "MutagenFile", lambda path, easy=True: audio)

    track = _read_track(archivo)
    assert track.title == "Título"
    assert track.artist == "Artista"
    assert track.album == "Álbum"
    assert track.duration == 12.5


def test_read_track_agrupa_artista_alternativo(tmp_path, monkeypatch):
    archivo = tmp_path / "cancion.mp3"
    archivo.write_bytes(b"")
    audio = SimpleNamespace(
        tags={"albumartist": ["Varios"], "performer": ["Nadie"]},
        info=SimpleNamespace(length=-3.0),
    )
    monkeypatch.setattr(library, "MutagenFile", lambda path, easy=True: audio)

    track = _read_track(archivo)
    assert track.artist == "Varios"
    assert track.duration == 0.0  # duraciones negativas se corrigen


def test_read_track_metadatos_raros_no_rompen(tmp_path, monkeypatch):
    archivo = tmp_path / "cancion.mp3"
    archivo.write_bytes(b"")

    # Duración imposible y etiqueta vacía: no debe impedir mostrar la pista.
    audio = SimpleNamespace(
        tags={"title": ""}, info=SimpleNamespace(length="no es numero")
    )
    monkeypatch.setattr(library, "MutagenFile", lambda path, easy=True: audio)

    track = _read_track(archivo)
    assert track.title == "cancion"  # reserva: el nombre del archivo
    assert track.duration == 0.0


# ------------------------------------------------------------------ scan_library
def test_scan_library_recursivo(music_library):
    tracks = scan_library(music_library, recursive=True)
    nombres = {t.path.name for t in tracks}
    assert nombres == {"suelta1.mp3", "suelta2.flac", "cancion.mp3", "otra.ogg"}
    # Ocultos fuera.
    assert all(not t.path.name.startswith(".") for t in tracks)
    # Orden estable por sort_key.
    claves = [t.sort_key for t in tracks]
    assert claves == sorted(claves)


def test_scan_library_no_recursivo(music_library):
    tracks = scan_library(music_library, recursive=False)
    assert {t.path.name for t in tracks} == {"suelta1.mp3", "suelta2.flac"}


def test_scan_library_raiz_inexistente(tmp_path):
    assert scan_library(tmp_path / "no-existe") == []


def test_scan_library_deduplica(music_library, tmp_path, monkeypatch):
    """Una misma ruta vista dos veces solo produce una pista."""
    original = library._iter_audio_paths
    duplicado = list(original(music_library, True)) + list(
        original(music_library, True)
    )
    monkeypatch.setattr(library, "_iter_audio_paths", lambda root, rec: duplicado)
    tracks = scan_library(music_library, recursive=True)
    assert len(tracks) == len(set(t.path for t in tracks))


def test_track_sort_key_casefold():
    base = dict(artist="Común", album="Álbum", duration=0.0, format="MP3")
    a = Track(Path("/x/a.mp3"), title="Zul", **base)
    b = Track(Path("/x/b.mp3"), title="azul", **base)
    # «Zul» y «azul» empatan al plegar mayúsculas; decide el nombre de archivo.
    assert b.sort_key < a.sort_key


# ------------------------------------------------------------------ scan_sections
def test_scan_sections_agrupa_por_carpeta(music_library):
    sections = scan_sections(music_library, recursive=True)
    assert [s.name for s in sections] == ["Musica", "Alpha", "Beta"]
    por_nombre = {s.name: s for s in sections}
    assert {t.path.name for t in por_nombre["Musica"].tracks} == {
        "suelta1.mp3",
        "suelta2.flac",
    }
    assert {t.path.name for t in por_nombre["Alpha"].tracks} == {"cancion.mp3"}
    assert {t.path.name for t in por_nombre["Beta"].tracks} == {"otra.ogg"}


def test_scan_sections_no_recursivo(music_library):
    sections = scan_sections(music_library, recursive=False)
    # Beta/sub no se explora: sin pistas directas, la sección Beta desaparece.
    # Alpha sí aporta su archivo suelto.
    assert [s.name for s in sections] == ["Musica", "Alpha"]


def test_scan_sections_vacia(tmp_path):
    vacia = tmp_path / "vacia"
    vacia.mkdir()
    assert scan_sections(vacia) == []


def test_scan_sections_raiz_inexistente(tmp_path):
    assert scan_sections(tmp_path / "no-existe") == []


def test_scan_sections_ignora_ocultas(tmp_path):
    root = tmp_path / "root"
    (root / ".secreta").mkdir(parents=True)
    (root / ".secreta" / "x.mp3").write_bytes(b"")
    assert scan_sections(root) == []


def test_section_es_dataclass():
    section = Section("x", [])
    assert isinstance(section, Section)
    assert section.name == "x"
