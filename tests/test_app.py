"""Pruebas de la interfaz Textual (:class:`syn.app.SynApp`).

Se ejecutan con el controlador sin cabeza de Textual (``run_test``), el
backend de audio dummy (ningún sonido real) y un servidor MPRIS falso: la
interfaz completa se prueba sin dispositivos ni red.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from textual.widgets import Input

from syn.app import SynApp, format_time
from syn.audio import DummyBackend
from syn.config import Config
from syn.lyrics import Lyrics
from syn.player import PlaybackState, Player


class FakeMpris:
    """Doble de MprisServer que registra las interacciones."""

    def __init__(self) -> None:
        self.started = 0
        self.stopped = 0
        self.updates = 0
        self.last: dict = {}

    def start(self) -> bool:
        self.started += 1
        return False

    def stop(self) -> None:
        self.stopped += 1

    def update(self, **kwargs) -> None:
        self.updates += 1
        self.last = kwargs


def _make_app(
    music_dir: Path,
    *,
    lyrics: bool = False,
    game_mode: bool = True,
    covers: bool = False,
    lyrics_fetcher=None,
):
    config = Config(
        music_dir=music_dir,
        recursive=True,
        game_mode=game_mode,
        covers=covers,
        mpris=False,
        lyrics=lyrics,
        audio_backend="dummy",
    )
    player = Player(volume=1.0, backend=DummyBackend())
    mpris = FakeMpris()
    if lyrics_fetcher is None:

        def _sin_letras(artist, title, duration):
            return None

        lyrics_fetcher = _sin_letras
    app = SynApp(
        config,
        player=player,
        mpris=mpris,
        lyrics_fetcher=lyrics_fetcher,
    )
    return app, player, mpris


async def _wait_library(app, pilot) -> None:
    """Espera a que el escaneo en segundo plano termine."""
    for _ in range(100):
        await pilot.pause(0.01)
        if app.sections or app.tracks:
            return
    raise AssertionError("el escaneo de la biblioteca no terminó")


# ------------------------------------------------------------------ utilidades
def test_format_time():
    assert format_time(None) == "--:--"
    assert format_time(0) == "0:00"
    assert format_time(65) == "1:05"
    assert format_time(3661) == "1:01:01"


# ------------------------------------------------------------------ arranque
@pytest.mark.asyncio
async def test_app_arranca_y_escanea(make_config, music_library):
    app, player, mpris = _make_app(music_library)
    async with app.run_test() as pilot:
        await _wait_library(app, pilot)

        # La sección activa es la raíz (2 pistas); hay 3 secciones en total.
        assert len(app.tracks) == 2
        assert len(app.sections) == 3
        assert mpris.started == 1
        assert player.state is PlaybackState.STOPPED


@pytest.mark.asyncio
async def test_app_sin_carpeta_de_musicia(tmp_path):
    app, player, mpris = _make_app(tmp_path / "no-existe")
    async with app.run_test() as pilot:
        await pilot.pause(0.05)
        assert app.tracks == []


@pytest.mark.asyncio
async def test_app_en_terminal_muy_pequena(make_config, music_library):
    """Accesibilidad: una terminal de 40×10 no debe romper la interfaz."""
    app, _, _ = _make_app(music_library)
    async with app.run_test(size=(40, 10)) as pilot:
        await pilot.pause(0.05)
        assert app.is_running


@pytest.mark.asyncio
async def test_carpeta_vacia(make_config, tmp_path):
    vacia = tmp_path / "vacia"
    vacia.mkdir()
    app, _, _ = _make_app(vacia)
    async with app.run_test() as pilot:
        await pilot.pause(0.05)
        assert app.sections == []


# ------------------------------------------------------------------ reproducción
@pytest.mark.asyncio
async def test_enter_reproduce_y_space_pausa(make_config, music_library):
    app, player, _ = _make_app(music_library)
    async with app.run_test() as pilot:
        await _wait_library(app, pilot)

        await pilot.press("enter")
        await pilot.pause(0.02)
        assert player.state is PlaybackState.PLAYING
        assert app.playing_track is not None
        assert app.playing_track.path.name in {
            "suelta1.mp3",
            "suelta2.flac",
            "cancion.mp3",
            "otra.ogg",
        }

        await pilot.press("space")
        await pilot.pause(0.02)
        assert player.state is PlaybackState.PAUSED

        await pilot.press("space")
        await pilot.pause(0.02)
        assert player.state is PlaybackState.PLAYING


@pytest.mark.asyncio
async def test_siguiente_y_anterior(make_config, music_library):
    app, player, _ = _make_app(music_library)
    async with app.run_test() as pilot:
        await _wait_library(app, pilot)

        await pilot.press("enter")
        await pilot.pause(0.02)
        primera = app.playing_track

        await pilot.press("n")
        await pilot.pause(0.02)
        assert app.playing_track is not primera

        await pilot.press("p")
        await pilot.pause(0.02)
        assert app.playing_track is primera


@pytest.mark.asyncio
async def test_volumen_silencio(make_config, music_library):
    app, player, _ = _make_app(music_library)
    async with app.run_test() as pilot:
        await _wait_library(app, pilot)

        await pilot.press("m")
        await pilot.pause(0.02)
        assert player.muted

        await pilot.press("m")
        await pilot.pause(0.02)
        assert not player.muted

        await pilot.press("y")
        await pilot.pause(0.02)
        await pilot.press("u")
        await pilot.pause(0.02)


# ------------------------------------------------------------------ búsqueda
@pytest.mark.asyncio
async def test_buscar_filtrla_lista(make_config, music_library):
    app, _, _ = _make_app(music_library)
    async with app.run_test() as pilot:
        await _wait_library(app, pilot)

        await pilot.press("slash")
        await pilot.pause(0.02)
        busqueda = app.query_one("#search-input")
        # Teclea como lo haría el usuario: valor nuevo + Input.Changed.
        busqueda.value = "suelta"
        app.on_input_changed(Input.Changed(busqueda, "suelta"))
        await pilot.pause(0.05)

        nombres = {t.path.name for t in app.tracks}
        assert nombres == {"suelta1.mp3", "suelta2.flac"}

        await pilot.press("escape")
        await pilot.pause(0.05)
        # Al cerrar la búsqueda vuelve la sección activa completa.
        assert len(app.tracks) == 2


# ------------------------------------------------------------------ letras
def _panel_text(panel) -> str:
    """Texto actual de un Static, sea cual sea su renderable."""
    renderable = panel.render()
    plain = getattr(renderable, "plain", None)
    if isinstance(plain, str):
        return plain
    return str(renderable)


@pytest.mark.asyncio
async def test_letras_desactivadas_no_buscan(make_config, music_library):
    def fetcher(artist, title, duration):
        raise AssertionError("no debería consultarse la red")

    app, _, _ = _make_app(
        music_library, lyrics=False, game_mode=False, lyrics_fetcher=fetcher
    )
    async with app.run_test() as pilot:
        await _wait_library(app, pilot)
        await pilot.press("enter")
        await pilot.pause(0.02)
        await pilot.press("l")
        await pilot.pause(0.1)

        panel = app.query_one("#lyrics-panel")
        assert "desactivadas" in _panel_text(panel).casefold()
        assert app.player.state is PlaybackState.PLAYING


@pytest.mark.asyncio
async def test_letras_se_muestran(make_config, music_library):
    def fetcher(artist, title, duration):
        return Lyrics(plain="La letra de prueba")

    app, _, _ = _make_app(
        music_library, lyrics=True, game_mode=False, lyrics_fetcher=fetcher
    )
    async with app.run_test() as pilot:
        await _wait_library(app, pilot)
        await pilot.press("enter")
        await pilot.pause(0.02)
        await pilot.press("l")
        # La búsqueda corre en un hilo; damos tiempo a pintarla.
        panel = app.query_one("#lyrics-panel")
        for _ in range(100):
            await pilot.pause(0.02)
            if "La letra de prueba" in _panel_text(panel):
                break
        else:
            pytest.fail("la letra nunca apareció en el panel")
        assert app._lyrics_plain == "La letra de prueba"


# ------------------------------------------------------------------ salida
@pytest.mark.asyncio
async def test_q_sale_y_libera_recursos(make_config, music_library):
    from textual import events

    app, player, mpris = _make_app(music_library)
    async with app.run_test() as pilot:
        await _wait_library(app, pilot)
        await pilot.press("enter")
        await pilot.pause(0.02)

        # La tecla «q» pide la salida; pilot.press esperaría a una pantalla
        # que ya se está cerrando, así que se invoca el manejador de teclas.
        app.on_key(events.Key("q", "q"))
        await pilot.pause(0.05)

    assert mpris.stopped >= 1
    assert not player.initialized


# ------------------------------------------------------- acciones de volumen
@pytest.mark.asyncio
async def test_acciones_de_volumen(make_config, music_library):
    app, player, _ = _make_app(music_library)
    async with app.run_test() as pilot:
        await _wait_library(app, pilot)

        app.action_volume_up()
        assert player.volume == pytest.approx(1.0)  # ya estaba a tope
        app.action_volume_down()
        assert player.volume == pytest.approx(0.95)
        app.action_toggle_mute()
        assert player.muted
        app.action_toggle_mute()
        assert not player.muted


# ------------------------------------------------------------- transparencia
@pytest.mark.asyncio
async def test_transparencia_alterna_clase(make_config, music_library):
    app, _, _ = _make_app(music_library)
    async with app.run_test() as pilot:
        await _wait_library(app, pilot)

        await pilot.press("t")
        await pilot.pause(0.02)
        assert app._transparent
        assert "transparent" in app.classes

        await pilot.press("t")
        await pilot.pause(0.02)
        assert not app._transparent
        assert "transparent" not in app.classes


# -------------------------------------------------------------- gaming mode
@pytest.mark.asyncio
async def test_gaming_mode_alterna_interfaz(make_config, music_library):
    app, _, _ = _make_app(music_library, game_mode=False, covers=False)
    async with app.run_test() as pilot:
        await _wait_library(app, pilot)

        await pilot.press("g")
        await pilot.pause(0.1)
        assert app._gaming
        assert "game-mode" in app.screen.classes

        # Con el modo ligero activo, las letras se rechazan.
        await pilot.press("l")
        await pilot.pause(0.05)
        assert not app._lyrics_visible

        await pilot.press("g")
        await pilot.pause(0.1)
        assert not app._gaming
        assert "game-mode" not in app.screen.classes


# ------------------------------------------------------ acciones del reproductor
@pytest.mark.asyncio
async def test_acciones_play_selected_y_toggle(make_config, music_library):
    app, player, _ = _make_app(music_library)
    async with app.run_test() as pilot:
        await _wait_library(app, pilot)

        # Sin selección previa: play_selected no reproduce nada.
        app.current_index = None
        track_list = app.query_one("#track-list")
        track_list.highlighted = None
        app.action_play_selected()
        assert player.state is PlaybackState.STOPPED

        # Con selección: reproduce.
        track_list.highlighted = 0
        app.action_play_selected()
        assert player.state is PlaybackState.PLAYING

        # Toggle pausa/reanuda y vuelve a reproducir tras un stop.
        app.action_toggle_playback()
        assert player.state is PlaybackState.PAUSED
        app._stop_playback()
        assert player.state is PlaybackState.STOPPED
        app.action_toggle_playback()  # parado: reproduce la selección
        assert player.state is PlaybackState.PLAYING


@pytest.mark.asyncio
async def test_anterior_siguiente_sin_seccion(make_config, music_library):
    app, player, _ = _make_app(music_library)
    async with app.run_test() as pilot:
        await _wait_library(app, pilot)

        # Sin pista sonando: ambas acciones arrancan la primera visible.
        app.action_next_track()
        await pilot.pause(0.02)
        assert player.state is PlaybackState.PLAYING

        app.current_index = None
        app.playing_track = None
        app.playing_section = None
        app.action_previous_track()
        await pilot.pause(0.02)
        assert player.state is PlaybackState.PLAYING


@pytest.mark.asyncio
async def test_error_al_reproducir_se_notifica(make_config, music_library, monkeypatch):
    from syn.audio import AudioError

    app, player, _ = _make_app(music_library)

    class Roto(player.backend.__class__):
        def load(self, path):
            raise AudioError("sin códec")

    player._backend = Roto()
    async with app.run_test() as pilot:
        await _wait_library(app, pilot)
        track_list = app.query_one("#track-list")
        track_list.highlighted = 0
        app.action_play_selected()
        await pilot.pause(0.05)

        # El error se captura: la interfaz sigue viva y sin pista.
        assert app.playing_track is None
        assert player.state is PlaybackState.STOPPED


# ---------------------------------------------------------------- secciones
@pytest.mark.asyncio
async def test_flechas_cambian_de_carpeta(make_config, music_library):
    app, _, _ = _make_app(music_library)
    async with app.run_test() as pilot:
        await _wait_library(app, pilot)
        assert app.section_index == 0

        await pilot.press("right")
        await pilot.pause(0.05)
        assert app.section_index == 1

        await pilot.press("left")
        await pilot.pause(0.05)
        assert app.section_index == 0


# --------------------------------------------------------------- acciones MPRIS
@pytest.mark.asyncio
async def test_acciones_mpris_controlan_la_reproduccion(make_config, music_library):
    app, player, mpris = _make_app(music_library)
    async with app.run_test() as pilot:
        await _wait_library(app, pilot)

        # play: arranca la selección.
        app.query_one("#track-list").highlighted = 0
        app._apply_mpris_action("play")
        await pilot.pause(0.02)
        assert player.state is PlaybackState.PLAYING

        # pause: pausa.
        app._apply_mpris_action("pause")
        await pilot.pause(0.02)
        assert player.state is PlaybackState.PAUSED

        # playpause: reanuda.
        app._apply_mpris_action("playpause")
        await pilot.pause(0.02)
        assert player.state is PlaybackState.PLAYING

        # next / previous.
        primera = app.playing_track
        app._apply_mpris_action("next")
        await pilot.pause(0.02)
        assert app.playing_track is not primera
        app._apply_mpris_action("previous")
        await pilot.pause(0.02)
        assert app.playing_track is primera

        # volume: ajusta el volumen del reproductor.
        app._apply_mpris_action("volume", 0.4)
        assert player.volume == pytest.approx(0.4)

        # stop: detiene todo.
        app._apply_mpris_action("stop")
        await pilot.pause(0.02)
        assert player.state is PlaybackState.STOPPED
        assert app.playing_track is None

        # El estado publicado refleja la parada (la pista seleccionada
        # sigue visible, pero en estado «Stopped»).
        assert mpris.last["status"] == "Stopped"
        assert mpris.last["has_track"] is True


@pytest.mark.asyncio
async def test_mpris_publica_la_pista_sonando(make_config, music_library):
    app, player, mpris = _make_app(music_library)
    async with app.run_test() as pilot:
        await _wait_library(app, pilot)
        app.query_one("#track-list").highlighted = 0
        await pilot.press("enter")
        await pilot.pause(0.05)

        assert mpris.last["status"] == "Playing"
        assert mpris.last["has_track"] is True
        assert mpris.last["title"] == app.playing_track.title
        assert mpris.last["track_id"].startswith("/org/mpris/MediaPlayer2/Track/")


# ------------------------------------------------------------------- letras
@pytest.mark.asyncio
async def test_letra_no_encontrada(make_config, music_library):
    app, _, _ = _make_app(
        music_library, lyrics=True, game_mode=False, lyrics_fetcher=lambda a, t, d: None
    )
    async with app.run_test() as pilot:
        await _wait_library(app, pilot)
        await pilot.press("enter")
        await pilot.pause(0.02)
        await pilot.press("l")

        panel = app.query_one("#lyrics-panel")
        for _ in range(100):
            await pilot.pause(0.02)
            if "no tiene la letra" in _panel_text(panel):
                break
        else:
            pytest.fail("el panel nunca mostró el aviso de letra no encontrada")


@pytest.mark.asyncio
async def test_letra_instrumental(make_config, music_library):
    app, _, _ = _make_app(
        music_library,
        lyrics=True,
        game_mode=False,
        lyrics_fetcher=lambda a, t, d: Lyrics(plain="", instrumental=True),
    )
    async with app.run_test() as pilot:
        await _wait_library(app, pilot)
        await pilot.press("enter")
        await pilot.pause(0.02)
        await pilot.press("l")

        panel = app.query_one("#lyrics-panel")
        for _ in range(100):
            await pilot.pause(0.02)
            if "instrumental" in _panel_text(panel).casefold():
                break
        else:
            pytest.fail("el panel nunca mostró el aviso de instrumental")


@pytest.mark.asyncio
async def test_letra_sincronizada_se_repinta(make_config, music_library):
    from syn.lyrics import LyricLine

    lineas = (
        LyricLine(time=0.0, text="primera"),
        LyricLine(time=1.0, text="segunda"),
        LyricLine(time=2.0, text="tercera"),
    )
    app, _, _ = _make_app(
        music_library,
        lyrics=True,
        game_mode=False,
        lyrics_fetcher=lambda a, t, d: Lyrics(synced=lineas),
    )
    async with app.run_test() as pilot:
        await _wait_library(app, pilot)
        await pilot.press("enter")
        await pilot.pause(0.02)
        await pilot.press("l")
        for _ in range(100):
            await pilot.pause(0.02)
            if app._lyrics_synced:
                break
        else:
            pytest.fail("la letra sincronizada nunca se cargó")

        # Al cambiar la posición, la ventana de letras se repinta.
        app._render_synced_lyrics(1.5)
        assert app._lyrics_index >= 0
        assert "tercera" in _panel_text(app.query_one("#lyrics-panel"))
