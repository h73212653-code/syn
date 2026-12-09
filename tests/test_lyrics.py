"""Pruebas de la obtención de letras (:mod:`syn.lyrics`).

No se hace ninguna petición real: ``_request_json`` y ``urlopen`` se
sustituyen por dobles.
"""

from __future__ import annotations

import io
import json
import urllib.error

import pytest

from syn import lyrics
from syn.lyrics import (
    Lyrics,
    _artist_tokens,
    _normalise,
    _search_best,
    clean_title,
    fetch_lyrics,
    fetch_lyrics_data,
    parse_lrc,
)


# ------------------------------------------------------------------ parse_lrc
def test_parse_lrc_basico():
    raw = "[00:12.00]Primera línea\n[01:02.50]Segunda\n"
    lineas = parse_lrc(raw)
    assert [(round(linea.time, 2), linea.text) for linea in lineas] == [
        (12.0, "Primera línea"),
        (62.5, "Segunda"),
    ]


def test_parse_lrc_multiples_marcas_ordenadas():
    raw = "[01:00.00][00:10.00]estrofa\n"
    lineas = parse_lrc(raw)
    assert [linea.time for linea in lineas] == [10.0, 60.0]
    assert all(linea.text == "estrofa" for linea in lineas)


def test_parse_lrc_offset_global():
    raw = "[offset:+500]\n[00:10.00]texto\n"
    lineas = parse_lrc(raw)
    assert lineas[0].time == pytest.approx(9.5)


def test_parse_lrc_etiquetas_de_metadata_ignoradas():
    raw = "[ar:Artista]\n[ti:Título]\n[00:01.00]letra\n"
    lineas = parse_lrc(raw)
    assert len(lineas) == 1
    assert lineas[0].text == "letra"


def test_parse_lrc_tiempo_por_palabra_limpiado():
    raw = "[00:01.00]ho<00:01.20>la <00:01.50>mundo\n"
    lineas = parse_lrc(raw)
    assert lineas[0].text == "hola mundo"


def test_parse_lrc_vacio():
    assert parse_lrc("") == ()
    assert parse_lrc("sin marcas") == ()


def test_lyrics_vacia_es_detectada():
    assert Lyrics().is_empty
    assert not Lyrics(plain="x").is_empty


# ------------------------------------------------------------------ limpieza de títulos
def test_clean_title_quita_ruido_de_youtube():
    assert clean_title("Cancion [Slowed + Reverb]") == "Cancion"
    assert clean_title("Cancion (Official Video)") == "Cancion"
    assert clean_title("Cancion [abcdefghijk] feat. Otro") == "Cancion"
    assert clean_title("Tema [Remix] - ") == "Tema"


def test_normalise_sin_acentos():
    assert _normalise("Ünicode ñ Áa!") == "unicode n aa"


def test_artist_tokens_separa_colaboraciones():
    tokens = _artist_tokens("Maroon 5, Wiz Khalifa & X feat. Y")
    assert "maroon 5" in tokens
    assert "wiz khalifa" in tokens


# ------------------------------------------------------------------ búsqueda
def test_search_best_sin_resultados(monkeypatch):
    monkeypatch.setattr(lyrics, "_search", lambda q: [])
    assert _search_best("Cancion", "Artista", 0.0) is None


def test_search_best_casa_artista_y_titulo(monkeypatch):
    monkeypatch.setattr(
        lyrics,
        "_search",
        lambda q: [
            {
                "id": 1,
                "trackName": "Cancion",
                "artistName": "Artista",
                "duration": 200.0,
                "syncedLyrics": "[00:01.00]x",
            }
        ],
    )
    resultado = _search_best("Cancion", "Artista", 200.0)
    assert resultado is not None
    assert resultado["trackName"] == "Cancion"


# ------------------------------------------------------------------ fetch
def test_fetch_sin_datos_devuelve_none(monkeypatch):
    monkeypatch.setattr(lyrics, "_request_json", lambda url: None)
    assert fetch_lyrics_data("Artista", "Cancion") is None


def test_fetch_rechaza_vacios():
    assert fetch_lyrics_data("", "Cancion") is None
    assert fetch_lyrics_data("Artista", "  ") is None


def test_fetch_letra_plana(monkeypatch):
    monkeypatch.setattr(
        lyrics,
        "_request_json",
        lambda url: {"plainLyrics": "Verso uno\nVerso dos"},
    )
    data = fetch_lyrics_data("Artista", "Cancion")
    assert data is not None
    assert data.plain == "Verso uno\nVerso dos"
    assert data.synced == ()


def test_fetch_reconstruye_plain_desde_synced(monkeypatch):
    monkeypatch.setattr(
        lyrics,
        "_request_json",
        lambda url: {"syncedLyrics": "[00:01.00]a\n[00:02.00]b"},
    )
    data = fetch_lyrics_data("Artista", "Cancion")
    assert data is not None
    assert data.plain == "a\nb"
    assert len(data.synced) == 2


def test_fetch_descarta_tiempos_si_la_version_no_cuadra(monkeypatch):
    monkeypatch.setattr(
        lyrics,
        "_request_json",
        lambda url: {
            "syncedLyrics": "[00:01.00]a\n[00:02.00]b",
            "duration": 300.0,  # la nuestra dura ~180 s: otra versión
        },
    )
    data = fetch_lyrics_data("Artista", "Cancion", duration=180.0)
    assert data is not None
    assert data.synced == ()  # tiempos descartados
    assert data.plain == "a\nb"  # pero el texto se conserva


def test_fetch_instrumental(monkeypatch):
    monkeypatch.setattr(lyrics, "_request_json", lambda url: None)
    data = fetch_lyrics_data("Artista", "Cancion (Instrumental)")
    assert data is not None
    assert data.instrumental


def test_fetch_lyrics_compatibilidad(monkeypatch):
    monkeypatch.setattr(lyrics, "_request_json", lambda url: None)
    assert fetch_lyrics("Artista", "Cancion") is None


def test_fetch_usa_titulo_limpido_en_segunda_pista(monkeypatch):
    urls: list[str] = []

    def responder(url):
        urls.append(url)
        # El título con ruido (%5B…%5D) no encuentra nada; el limpio sí.
        if "%5B" in url or "%5D" in url:
            return None
        return {"plainLyrics": "letra real"}

    monkeypatch.setattr(lyrics, "_request_json", responder)
    data = fetch_lyrics_data("Artista", "Cancion [Slowed]")
    assert data is not None
    assert data.plain == "letra real"
    assert len(urls) >= 2


# ------------------------------------------------------------------ _request_json
class FakeResponse(io.BytesIO):
    def __init__(self, payload: bytes, status: int = 200):
        super().__init__(payload)
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
        return False


def test_request_json_exito(monkeypatch):
    payload = json.dumps({"plainLyrics": "hola"}).encode()
    calls = []

    def fake_urlopen(request, timeout=None):
        calls.append(request)
        return FakeResponse(payload)

    monkeypatch.setattr(lyrics.urllib.request, "urlopen", fake_urlopen)
    resultado = lyrics._request_json("https://lrclib.net/api/get?x=1")
    assert resultado == {"plainLyrics": "hola"}
    assert calls[0].get_header("User-agent").startswith("syn-tui/")


def test_request_json_error_http(monkeypatch):
    def fake_urlopen(request, timeout=None):
        raise urllib.error.HTTPError(request.full_url, 404, "no encontrado", {}, None)

    monkeypatch.setattr(lyrics.urllib.request, "urlopen", fake_urlopen)
    assert lyrics._request_json("https://x") is None


def test_request_json_reintenta_en_429(monkeypatch):
    intentos = {"n": 0}
    esperas = []

    def fake_urlopen(request, timeout=None):
        intentos["n"] += 1
        raise urllib.error.HTTPError(request.full_url, 429, "demasiadas", {}, None)

    monkeypatch.setattr(lyrics.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(lyrics.time, "sleep", esperas.append)
    assert lyrics._request_json("https://x") is None
    assert intentos["n"] == 2  # reintento tras la espera
    assert len(esperas) == 1
