"""Pruebas de los backends de audio (:mod:`syn.audio`).

No se toca ningún dispositivo real: el backend pygame se prueba con un
``pygame`` falso inyectado en ``sys.modules`` y el resto usa ``DummyBackend``.
"""

from __future__ import annotations

import sys
import types

import pytest

from syn.audio import (
    AudioBackend,
    AudioError,
    DummyBackend,
    PygameBackend,
    create_backend,
)


# ------------------------------------------------------------------ factoría
def test_factoria_por_defecto_es_pygame():
    assert isinstance(create_backend(), PygameBackend)
    assert isinstance(create_backend("auto"), PygameBackend)
    assert isinstance(create_backend("AUTO"), PygameBackend)


def test_factoria_dummy():
    assert isinstance(create_backend("dummy"), DummyBackend)


def test_factoria_desconocida():
    with pytest.raises(AudioError, match="desconocido"):
        create_backend("theremin")


def test_factoria_respeta_entorno(monkeypatch):
    monkeypatch.setenv("SYN_AUDIO_BACKEND", "dummy")
    assert isinstance(create_backend(), DummyBackend)


# ------------------------------------------------------------------ reloj falso
class FakeClock:
    """Reloj controlable para probar la posición sin esperar."""

    def __init__(self) -> None:
        self.now = 0.0

    def monotonic(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


@pytest.fixture
def clock(monkeypatch):
    fake = FakeClock()
    monkeypatch.setattr("syn.audio.time", fake)
    return fake


# ------------------------------------------------------------------ DummyBackend
def test_dummy_ciclo_de_reproduccion(clock):
    backend = DummyBackend()
    backend.initialize()
    backend.load("/musica/cancion.mp3")
    assert backend.loaded_path == "/musica/cancion.mp3"

    backend.play()
    assert backend.is_busy()

    clock.advance(2.5)
    assert backend.position_ms() == 2500

    backend.pause()
    assert backend.paused
    assert not backend.is_busy()
    clock.advance(10.0)
    assert backend.position_ms() == 2500  # pausado: el reloj no cuenta

    backend.unpause()
    clock.advance(0.5)
    assert backend.position_ms() == 3000

    backend.stop()
    assert backend.position_ms() == 3000
    assert not backend.is_busy()


def test_dummy_play_sin_cargar_falla():
    backend = DummyBackend()
    with pytest.raises(AudioError, match="No hay ninguna pista"):
        backend.play()


def test_dummy_finish_deja_de_estar_ocupado(clock):
    backend = DummyBackend()
    backend.load("/x.mp3")
    backend.play()
    assert backend.is_busy()
    backend.finish()
    assert not backend.is_busy()


def test_dummy_reanudar_tras_finish_reinicia(clock):
    backend = DummyBackend()
    backend.load("/x.mp3")
    backend.play()
    clock.advance(1.0)
    backend.finish()
    backend.play()
    assert backend.position_ms() == 0
    assert backend.is_busy()


def test_dummy_volumen_se_recorta():
    backend = DummyBackend()
    backend.set_volume(2.0)
    assert backend.volume == 1.0
    backend.set_volume(-1.0)
    assert backend.volume == 0.0


def test_dummy_load_reinicia_estado(clock):
    backend = DummyBackend()
    backend.load("/a.mp3")
    backend.play()
    clock.advance(3.0)
    backend.load("/b.mp3")
    assert backend.position_ms() == 0
    assert not backend.is_busy()


def test_dummy_quit_libera():
    backend = DummyBackend()
    backend.load("/x.mp3")
    backend.play()
    backend.quit()
    assert backend.loaded_path is None
    assert not backend.is_busy()


# ---------------------------------------------------------------- PygameBackend (falso)
class FakeMusic:
    """Doble de ``pygame.mixer.music`` que registra las llamadas."""

    def __init__(self, fail_on: str | None = None) -> None:
        self.calls: list[str] = []
        self.loaded: str | None = None
        self.pos = 1234
        self.busy = True
        self.fail_on = fail_on

    def _maybe_fail(self, name: str) -> None:
        if self.fail_on == name:
            raise RuntimeError(f"fallo simulado en {name}")

    def stop(self):
        self.calls.append("stop")

    def load(self, path):
        self._maybe_fail("load")
        self.loaded = path
        self.calls.append("load")

    def play(self):
        self.calls.append("play")

    def pause(self):
        self.calls.append("pause")

    def unpause(self):
        self.calls.append("unpause")

    def set_volume(self, value):
        self.calls.append(f"volume:{value}")

    def get_pos(self):
        return self.pos

    def get_busy(self):
        return self.busy


def install_fake_pygame(
    monkeypatch, fail_init: bool = False, fail_on: str | None = None
):
    """Inyecta un módulo ``pygame`` falso y devuelve su ``music``."""
    music = FakeMusic(fail_on=fail_on)

    def pre_init(*args, **kwargs):
        pass

    def init():
        if fail_init:
            raise RuntimeError("sin dispositivo de audio")

    pygame = types.ModuleType("pygame")
    pygame.mixer = types.SimpleNamespace(
        pre_init=pre_init, init=init, music=music, quit=lambda: None
    )
    monkeypatch.setitem(sys.modules, "pygame", pygame)
    return music


def test_pygame_inicializa_y_carga(monkeypatch):
    music = install_fake_pygame(monkeypatch)
    backend = PygameBackend()
    backend.initialize()
    backend.initialize()  # idempotente

    backend.load("/musica/cancion.mp3")
    assert music.loaded == "/musica/cancion.mp3"
    assert "play" not in music.calls

    backend.play()
    backend.pause()
    backend.unpause()
    backend.set_volume(0.5)
    assert backend.position_ms() == 1234
    assert backend.is_busy()

    backend.stop()
    assert "stop" in music.calls


def test_pygame_sin_inicializar_falla():
    backend = PygameBackend()
    with pytest.raises(AudioError, match="no está inicializado"):
        backend.load("/x.mp3")


def test_pygame_falla_si_no_hay_pygame(monkeypatch):
    # ``None`` en sys.modules hace que «import pygame» lance ImportError.
    monkeypatch.setitem(sys.modules, "pygame", None)
    backend = PygameBackend()
    with pytest.raises(AudioError, match="pygame-ce no está instalado"):
        backend.initialize()


def test_pygame_falla_si_el_audio_no_arranca(monkeypatch):
    install_fake_pygame(monkeypatch, fail_init=True)
    backend = PygameBackend()
    with pytest.raises(AudioError, match="PipeWire"):
        backend.initialize()


def test_pygame_error_al_cargar_incluye_la_ruta(monkeypatch):
    install_fake_pygame(monkeypatch, fail_on="load")
    backend = PygameBackend()
    backend.initialize()
    with pytest.raises(AudioError, match="corrupto.mp3"):
        backend.load("/musica/corrupto.mp3")


def test_pygame_metodos_seguros_sin_inicializar():
    backend = PygameBackend()
    backend.stop()  # no debe lanzar
    backend.set_volume(0.5)
    assert backend.position_ms() == 0
    assert not backend.is_busy()
    backend.quit()


def test_pygame_quit_libera(monkeypatch):
    install_fake_pygame(monkeypatch)
    backend = PygameBackend()
    backend.initialize()
    backend.quit()
    assert not backend.initialized
    assert backend._music is None


def test_backend_es_interfaz():
    assert issubclass(PygameBackend, AudioBackend)
    assert issubclass(DummyBackend, AudioBackend)
