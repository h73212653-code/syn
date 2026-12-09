"""Pruebas de extracción de carátulas y portadas de reserva (:mod:`syn.artwork`).

Pillow y mutagen son reales; lo que se sustituye es ``MutagenFile`` para
no depender de archivos de audio verosímiles.
"""

from __future__ import annotations

import base64
from pathlib import Path
from types import SimpleNamespace

from mutagen.flac import Picture
from PIL import Image

from syn import artwork
from syn.artwork import (
    _extract_embedded_cover,
    _normalize_cover,
    _seed,
    create_placeholder,
    extract_cover_bytes,
    load_cover,
)
from syn.library import Track


def _track(path: Path, title: str = "T") -> Track:
    return Track(path, title, "Artista", "Álbum", 0.0, "MP3")


def _fake_audio(monkeypatch, audio):
    monkeypatch.setattr(artwork, "MutagenFile", lambda path: audio)


# ------------------------------------------------- _extract_embedded_cover
def test_extraccion_mutation_que_falla_devuelve_none(tmp_path, monkeypatch):
    def explosion(path):
        raise RuntimeError("archivo corrupto")

    monkeypatch.setattr(artwork, "MutagenFile", explosion)
    assert _extract_embedded_cover(tmp_path / "x.mp3") is None


def test_extraccion_audio_none_devuelve_none(tmp_path, monkeypatch):
    _fake_audio(monkeypatch, None)
    assert _extract_embedded_cover(tmp_path / "x.xyz") is None


def test_extraccion_flac_bloque_picture(tmp_path, monkeypatch):
    picture = SimpleNamespace(data=b"\x89PNG-falso")
    _fake_audio(monkeypatch, SimpleNamespace(pictures=[picture], tags=None))
    assert _extract_embedded_cover(tmp_path / "x.flac") == b"\x89PNG-falso"


def test_extraccion_flac_picture_rota_cae_a_tags(tmp_path, monkeypatch):
    class Roto:
        @property
        def data(self):
            raise AttributeError("sin data")

    _fake_audio(monkeypatch, SimpleNamespace(pictures=[Roto()], tags=None))
    assert _extract_embedded_cover(tmp_path / "x.flac") is None


def test_extraccion_mp3_apic_prefiere_frontal(tmp_path, monkeypatch):
    frontal = SimpleNamespace(type=3, data=b"frontal")
    otra = SimpleNamespace(type=2, data=b"otra")
    tags = SimpleNamespace(getall=lambda key: [otra, frontal])
    _fake_audio(monkeypatch, SimpleNamespace(pictures=None, tags=tags))
    assert _extract_embedded_cover(tmp_path / "x.mp3") == b"frontal"


def test_extraccion_apic_con_tipos_raros(tmp_path, monkeypatch):
    malo = SimpleNamespace(type="no-numero", data=b"malo")
    bueno = SimpleNamespace(type=3, data=b"bueno")
    tags = SimpleNamespace(getall=lambda key: [bueno, malo])
    _fake_audio(monkeypatch, SimpleNamespace(pictures=None, tags=tags))
    assert _extract_embedded_cover(tmp_path / "x.mp3") == b"bueno"


def test_extraccion_getall_no_disponible(tmp_path, monkeypatch):
    tags = SimpleNamespace(getall=lambda key: (_ for _ in ()).throw(TypeError))
    _fake_audio(monkeypatch, SimpleNamespace(pictures=None, tags=tags))
    assert _extract_embedded_cover(tmp_path / "x.mp3") is None


def test_extraccion_apic_sin_datos(tmp_path, monkeypatch):
    roto = SimpleNamespace(type=3)  # sin atributo data
    tags = SimpleNamespace(getall=lambda key: [roto])
    _fake_audio(monkeypatch, SimpleNamespace(pictures=None, tags=tags))
    assert _extract_embedded_cover(tmp_path / "x.mp3") is None


def test_extraccion_ogg_metadata_block_picture(tmp_path, monkeypatch):
    picture = Picture()
    picture.data = b"\xff\xd8\xff-falsa-jpeg"
    crudo = picture.write()
    tags = SimpleNamespace(
        getall=lambda key: [],
        get=lambda key: base64.b64encode(crudo).decode(),
    )
    _fake_audio(monkeypatch, SimpleNamespace(pictures=None, tags=tags))
    resultado = _extract_embedded_cover(tmp_path / "x.opus")
    assert resultado == b"\xff\xd8\xff-falsa-jpeg"


def test_extraccion_ogg_lista_de_bloques(tmp_path, monkeypatch):
    picture = Picture()
    picture.data = b"jpeg-en-lista"
    crudo = picture.write()
    tags = SimpleNamespace(
        getall=lambda key: [],
        get=lambda key: [base64.b64encode(crudo).decode(), "otro"],
    )
    _fake_audio(monkeypatch, SimpleNamespace(pictures=None, tags=tags))
    assert _extract_embedded_cover(tmp_path / "x.ogg") == b"jpeg-en-lista"


def test_extraccion_metadata_block_picture_corrupto(tmp_path, monkeypatch):
    tags = SimpleNamespace(
        getall=lambda key: [],
        get=lambda key: "###no-es-base64###",
    )
    _fake_audio(monkeypatch, SimpleNamespace(pictures=None, tags=tags))
    assert _extract_embedded_cover(tmp_path / "x.ogg") is None


def test_extraccion_covr_mp4(tmp_path, monkeypatch):
    tags = SimpleNamespace(getall=lambda key: [], get=lambda key: [b"portada-mp4"])
    _fake_audio(monkeypatch, SimpleNamespace(pictures=None, tags=tags))
    assert _extract_embedded_cover(tmp_path / "x.m4a") == b"portada-mp4"


def test_extraccion_tags_sin_metodos(tmp_path, monkeypatch):
    tags = SimpleNamespace()
    _fake_audio(monkeypatch, SimpleNamespace(pictures=None, tags=tags))
    assert _extract_embedded_cover(tmp_path / "x.mp3") is None


# ------------------------------------------------------------ _normalize_cover
def test_normalize_recorta_a_cuadrado():
    imagen = Image.new("RGB", (400, 200))
    resultado = _normalize_cover(imagen)
    assert resultado.size == (200, 200)
    assert resultado.mode == "RGB"


def test_normalize_aplana_transparencia():
    imagen = Image.new("RGBA", (120, 80), (255, 0, 0, 128))
    resultado = _normalize_cover(imagen)
    assert resultado.mode == "RGB"
    assert resultado.size == (80, 80)


def test_normalize_limita_tamaño_grande():
    imagen = Image.new("RGB", (1600, 1600), (10, 20, 30))
    resultado = _normalize_cover(imagen)
    assert resultado.size == (1400, 1400)


# -------------------------------------------------------------------- _seed
def test_seed_es_estable_y_distingue():
    pista = _track(Path("/x/a.mp3"))
    misma = _track(Path("/x/a.mp3"))
    # La semilla sale de título|artista|álbum: cambia el título, no la ruta.
    otro_titulo = Track(Path("/x/a.mp3"), "Otro título", "Artista", "Álbum", 0.0, "MP3")
    assert _seed(pista) == _seed(misma)
    assert _seed(pista) != _seed(otro_titulo)
    assert _seed(None) != _seed(pista)


# --------------------------------------------------------- create_placeholder
def test_placeholder_es_imagen_valida():
    imagen = create_placeholder(_track(Path("/x/a.mp3")))
    assert imagen.size == (1000, 1000)
    assert imagen.mode == "RGB"


def test_placeholder_depende_de_la_pista():
    uno = create_placeholder(_track(Path("/x/a.mp3"), "Uno"))
    otro = create_placeholder(_track(Path("/x/a.mp3"), "Otro"))
    assert uno.tobytes() != otro.tobytes()


def test_placeholder_sin_pista():
    imagen = create_placeholder(None)
    assert imagen.size == (1000, 1000)


def test_placeholder_recorta_artistos_largos():
    pista = Track(Path("/x/a.mp3"), "T", "A" * 50, "Á", 0.0, "MP3")
    imagen = create_placeholder(pista)  # no debe reventar al dibujar
    assert imagen.size == (1000, 1000)


# ---------------------------------------------------------------- load_cover
def test_load_cover_usa_incrustada(tmp_path, monkeypatch):
    png = Image.new("RGB", (300, 300), (5, 100, 200))
    buffer = tmp_path / "c.png"
    png.save(buffer)

    monkeypatch.setattr(
        artwork, "_extract_embedded_cover", lambda path: buffer.read_bytes()
    )
    imagen = load_cover(_track(tmp_path / "a.mp3"))
    assert imagen.size == (300, 300)


def test_load_cover_bytes_invalidos_cae_a_placeholder(tmp_path, monkeypatch):
    monkeypatch.setattr(
        artwork, "_extract_embedded_cover", lambda path: b"no-es-imagen"
    )
    imagen = load_cover(_track(tmp_path / "a.mp3"))
    assert imagen.size == (1000, 1000)  # la portada generada


def test_load_cover_sin_incrustada(tmp_path, monkeypatch):
    monkeypatch.setattr(artwork, "_extract_embedded_cover", lambda path: None)
    imagen = load_cover(_track(tmp_path / "a.mp3"))
    assert imagen.size == (1000, 1000)


def test_extract_cover_bytes_delegación(tmp_path, monkeypatch):
    monkeypatch.setattr(artwork, "_extract_embedded_cover", lambda path: b"crudo")
    assert extract_cover_bytes(_track(tmp_path / "a.mp3")) == b"crudo"


def test_extract_cover_bytes_sin_datos(tmp_path, monkeypatch):
    monkeypatch.setattr(artwork, "_extract_embedded_cover", lambda path: None)
    assert extract_cover_bytes(_track(tmp_path / "a.mp3")) is None
