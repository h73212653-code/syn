"""Pruebas de la máquina de estados de reproducción (:mod:`syn.player`).

Se usa siempre ``DummyBackend`` (o dobles): nunca hay audio real.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from syn.audio import AudioBackend, AudioError, DummyBackend
from syn.player import PlaybackError, PlaybackState, Player


class BrokenBackend(AudioBackend):
    """Backend que falla al inicializar."""

    name = "broken"

    def initialize(self):
        raise AudioError("sin sonido")

    def load(self, path): ...
    def play(self): ...
    def pause(self): ...
    def unpause(self): ...
    def stop(self): ...
    def set_volume(self, value): ...
    def position_ms(self):
        return 0

    def is_busy(self):
        return False

    def quit(self): ...


class LoadFailBackend(DummyBackend):
    """Backend cuyo ``load`` siempre falla."""

    def load(self, path):
        raise AudioError(f"No se pudo cargar «{path}»")


@pytest.fixture
def player():
    return Player(volume=0.8, backend=DummyBackend())


@pytest.fixture
def pista(tmp_path):
    archivo = tmp_path / "cancion.mp3"
    archivo.write_bytes(b"")
    return archivo


# ------------------------------------------------------------------ reproducción
def test_reproducir_cambia_estado(player, pista):
    player.play(pista)
    assert player.state is PlaybackState.PLAYING
    assert player.current == pista
    assert player.backend.loaded_path == str(pista)
    assert player.initialized


def test_toggle_pause(player, pista):
    player.play(pista)
    assert player.toggle_pause() is PlaybackState.PAUSED
    assert player.backend.paused
    assert player.toggle_pause() is PlaybackState.PLAYING
    assert not player.backend.paused


def test_toggle_pause_sin_pista(player):
    assert player.toggle_pause() is PlaybackState.STOPPED


def test_stop(player, pista):
    player.play(pista)
    player.stop()
    assert player.state is PlaybackState.STOPPED
    assert player.current is None


def test_pista_terminada(player, pista):
    player.play(pista)
    assert not player.finished()
    player.backend.finish()
    assert player.finished()


def test_finished_en_pausa_o_parado(player, pista):
    player.play(pista)
    player.toggle_pause()
    assert not player.finished()
    player.stop()
    assert not player.finished()


def test_posicion_con_backend_dummy(pista):
    player = Player(backend=DummyBackend())
    assert player.position() == 0.0  # sin inicializar
    player.play(pista)
    assert player.position() == 0.0


# ------------------------------------------------------------------ volumen y silencio
def test_volumen_inicial(player):
    assert player.volume == 0.8
    assert player.effective_volume == 0.8


def test_volumen_se_recorta():
    player = Player(backend=DummyBackend())
    assert player.set_volume(1.7) == 1.0
    assert player.set_volume(-0.3) == 0.0


def test_change_volume(player):
    assert player.change_volume(0.05) == pytest.approx(0.85)
    assert player.change_volume(-0.85) == pytest.approx(0.0)


def test_silenciar_y_restaurar(player):
    assert player.toggle_mute() is True
    assert player.muted
    assert player.effective_volume == 0.0

    assert player.toggle_mute() is False
    assert not player.muted
    assert player.effective_volume == 0.8


def test_silenciar_con_volumen_cero_restaura(player):
    player.set_volume(0.0)
    player.toggle_mute()  # silencia (ya estaba a 0)
    player.toggle_mute()  # restaura el volumen recordado
    assert player.volume > 0.0


def test_subir_volumen_desmutea(player):
    player.toggle_mute()
    player.set_volume(0.5)
    assert not player.muted


# ------------------------------------------------------------------ inicialización
def test_error_de_inicializacion_es_controlado():
    player = Player(backend=BrokenBackend())
    with pytest.raises(PlaybackError, match="sin sonido"):
        player.play(Path("/x.mp3"))


def test_error_al_cargar_es_controlado(player, pista):
    player._backend = LoadFailBackend()
    with pytest.raises(PlaybackError, match="cancion.mp3"):
        player.play(pista)
    assert player.state is PlaybackState.STOPPED
    assert player.current is None


def test_fallback_opus_a_transcodificado(pista, tmp_path, monkeypatch):
    """Si SDL_mixer no carga un .opus, se convierte a FLAC y se reintenta."""
    opus = tmp_path / "cancion.opus"
    opus.write_bytes(b"")
    flac = tmp_path / "flac-falso.flac"
    flac.write_bytes(b"")

    calls: list[str] = []

    class OpusFailBackend(DummyBackend):
        def load(self, path):
            calls.append(path)
            if path.endswith(".opus"):
                raise AudioError("opus no soportado")
            super().load(path)

    monkeypatch.setattr("syn.player.transcode_to_flac", lambda p: flac)
    player = Player(backend=OpusFailBackend())
    player.play(opus)

    assert calls == [str(opus), str(flac)]
    assert player.state is PlaybackState.PLAYING


def test_fallback_no_aplica_a_otros_formatos(pista, monkeypatch):
    monkeypatch.setattr(
        "syn.player.transcode_to_flac",
        lambda p: pytest.fail("no debería transcodificar un .mp3"),
    )
    player = Player(backend=LoadFailBackend())
    with pytest.raises(PlaybackError):
        player.play(pista)


def test_m4a_se_transcodifica_antes(pista, tmp_path, monkeypatch):
    m4a = tmp_path / "cancion.m4a"
    m4a.write_bytes(b"")
    flac = tmp_path / "flac-falso.flac"
    flac.write_bytes(b"")
    monkeypatch.setattr("syn.player.transcode_to_flac", lambda p: flac)

    backend = DummyBackend()
    player = Player(backend=backend)
    player.play(m4a)
    assert backend.loaded_path == str(flac)


def test_error_de_transcodificado_es_controlado(tmp_path, monkeypatch):
    from syn.transcode import TranscodeError

    m4a = tmp_path / "cancion.m4a"
    m4a.write_bytes(b"")

    def explode(path):
        raise TranscodeError("hace falta ffmpeg")

    monkeypatch.setattr("syn.player.transcode_to_flac", explode)
    player = Player(backend=DummyBackend())
    with pytest.raises(PlaybackError, match="ffmpeg"):
        player.play(m4a)


# ------------------------------------------------------------------ apagado
def test_shutdown_libera_el_backend():
    backend = DummyBackend()
    player = Player(backend=backend)
    player.shutdown()  # sin inicializar: no debe lanzar
    player._ensure_initialized()
    player.shutdown()
    assert not player.initialized
    assert player.state is PlaybackState.STOPPED


def test_shutdown_con_backend_roto_no_lanza():
    class RudeBackend(BrokenBackend):
        def quit(self):
            raise AudioError("adiós")

    player = Player(backend=RudeBackend())
    player._initialized = True
    player.shutdown()
    assert not player.initialized
