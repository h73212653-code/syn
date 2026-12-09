"""Backends de audio de SYN.

La interfaz :class:`AudioBackend` describe el mínimo que necesita
:class:`~syn.player.Player`. Hay dos implementaciones:

* :class:`PygameBackend`: reproducción real con pygame-ce (SDL_mixer). Se
  importa de forma perezosa, así que una instalación mínima puede abrir SYN
  y explorar la biblioteca sin cargar pygame.
* :class:`DummyBackend`: motor silencioso con reloj simulado. Sirve para
  pruebas automatizadas (CI sin servidor de sonido) y para el modo
  ``--audio-backend dummy``.

La factoría :func:`create_backend` elige backend según el nombre recibido, la
variable ``SYN_AUDIO_BACKEND`` o el valor «auto» (pygame real).
"""

from __future__ import annotations

import os
import time
from abc import ABC, abstractmethod
from typing import Any

# Debe definirse antes de importar pygame para no ensuciar la TUI.
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

AUDIO_BACKENDS = ("auto", "pygame", "dummy")


class AudioError(RuntimeError):
    """El backend de audio no está disponible o ha fallado."""


class AudioBackend(ABC):
    """Interfaz mínima de un motor de reproducción."""

    #: Nombre para diagnóstico (``pygame``, ``dummy``…).
    name: str = "?"

    @abstractmethod
    def initialize(self) -> None:
        """Prepara el dispositivo de audio. Idempotente."""

    @abstractmethod
    def load(self, path: str) -> None:
        """Carga una pista y la deja lista (implícitamente detiene la actual)."""

    @abstractmethod
    def play(self) -> None:
        """Reanuda/desbloquea la reproducción de lo cargado."""

    @abstractmethod
    def pause(self) -> None:
        """Pausa la reproducción."""

    @abstractmethod
    def unpause(self) -> None:
        """Reanuda una pausa."""

    @abstractmethod
    def stop(self) -> None:
        """Detiene la reproducción."""

    @abstractmethod
    def set_volume(self, value: float) -> None:
        """Fija el volumen (0.0–1.0)."""

    @abstractmethod
    def position_ms(self) -> int:
        """Milisegundos reproducidos de la pista actual."""

    @abstractmethod
    def is_busy(self) -> bool:
        """True mientras haya una pista en curso (no pausada)."""

    @abstractmethod
    def quit(self) -> None:
        """Libera el dispositivo de audio."""

    @property
    def initialized(self) -> bool:
        """True si el dispositivo de audio está preparado."""
        return getattr(self, "_initialized", False)


class PygameBackend(AudioBackend):
    """Reproducción real mediante ``pygame.mixer.music``."""

    name = "pygame"

    def __init__(self) -> None:
        self._initialized = False
        # ``pygame.mixer.music`` se importa de forma perezosa: mypy no
        # conoce su tipo y lo tratamos como ``Any`` a propósito.
        self._music: Any = None

    def initialize(self) -> None:
        if self._initialized:
            return
        try:
            import pygame
        except ImportError as exc:
            raise AudioError(
                "pygame-ce no está instalado, no se puede reproducir audio. "
                "Instala la dependencia base (pip install pygame-ce) o usa "
                "«syn --audio-backend dummy» para explorar sin sonido."
            ) from exc
        try:
            pygame.mixer.pre_init(44100, -16, 2, 2048)
            pygame.mixer.init()
        except Exception as exc:  # pygame.error y errores de dispositivo
            raise AudioError(
                "No se pudo inicializar el audio. "
                "Comprueba que PipeWire/PulseAudio esté activo."
            ) from exc
        self._music = pygame.mixer.music
        self._initialized = True

    def _require(self) -> Any:
        if not self._initialized or self._music is None:
            raise AudioError("El backend de audio no está inicializado.")
        return self._music

    def load(self, path: str) -> None:
        music = self._require()
        try:
            music.stop()
            music.load(path)
        except Exception as exc:
            raise AudioError(f"No se pudo cargar «{path}»: {exc}") from exc

    def play(self) -> None:
        music = self._require()
        try:
            music.play()
        except Exception as exc:
            raise AudioError(f"No se pudo iniciar la reproducción: {exc}") from exc

    def pause(self) -> None:
        music = self._require()
        try:
            music.pause()
        except Exception as exc:
            raise AudioError(f"No se pudo pausar: {exc}") from exc

    def unpause(self) -> None:
        music = self._require()
        try:
            music.unpause()
        except Exception as exc:
            raise AudioError(f"No se pudo reanudar: {exc}") from exc

    def stop(self) -> None:
        if not self._initialized:
            return
        try:
            self._require().stop()
        except Exception:
            pass

    def set_volume(self, value: float) -> None:
        if not self._initialized:
            return
        try:
            self._require().set_volume(value)
        except Exception:
            pass

    def position_ms(self) -> int:
        if not self._initialized:
            return 0
        try:
            milliseconds = self._require().get_pos()
        except Exception:
            return 0
        if milliseconds is None or milliseconds < 0:
            return 0
        return int(milliseconds)

    def is_busy(self) -> bool:
        if not self._initialized:
            return False
        try:
            return bool(self._require().get_busy())
        except Exception:
            return False

    def quit(self) -> None:
        if not self._initialized:
            return
        try:
            self._require().stop()
        except Exception:
            pass
        try:
            import pygame

            pygame.mixer.quit()
        except Exception:
            pass
        self._initialized = False
        self._music = None


class DummyBackend(AudioBackend):
    """Motor silencioso: misma interfaz, sin dispositivo de audio.

    Mantiene un reloj con :func:`time.monotonic` para que la posición avance
    como en una reproducción real. :meth:`finish` permite simular el final de
    una pista en las pruebas.
    """

    name = "dummy"

    def __init__(self) -> None:
        self._initialized = False
        self.loaded_path: str | None = None
        self._playing = False
        self._paused = False
        self._finished = False
        self._volume = 1.0
        self._offset = 0.0
        self._started_at = 0.0

    @property
    def paused(self) -> bool:
        return self._paused

    def initialize(self) -> None:
        self._initialized = True

    def load(self, path: str) -> None:
        self.initialize()
        self.loaded_path = path
        self._playing = False
        self._paused = False
        self._finished = False
        self._offset = 0.0

    def play(self) -> None:
        self.initialize()
        if self.loaded_path is None:
            raise AudioError("No hay ninguna pista cargada.")
        if self._finished:
            self._offset = 0.0
            self._finished = False
        self._playing = True
        self._paused = False
        self._started_at = time.monotonic()

    def pause(self) -> None:
        if self._playing and not self._paused:
            self._offset += time.monotonic() - self._started_at
            self._paused = True

    def unpause(self) -> None:
        if self._playing and self._paused:
            self._started_at = time.monotonic()
            self._paused = False

    def stop(self) -> None:
        if self._playing and not self._paused:
            self._offset += time.monotonic() - self._started_at
        self._playing = False
        self._paused = False

    def set_volume(self, value: float) -> None:
        self._volume = max(0.0, min(1.0, value))

    @property
    def volume(self) -> float:
        return self._volume

    def position_ms(self) -> int:
        if not self._playing:
            return int(self._offset * 1000)
        if self._paused:
            return int(self._offset * 1000)
        return int((self._offset + time.monotonic() - self._started_at) * 1000)

    def is_busy(self) -> bool:
        return self._playing and not self._paused and not self._finished

    def finish(self) -> None:
        """Simula que la pista llegó a su final."""
        self._finished = True
        self._playing = False

    def quit(self) -> None:
        self.stop()
        self._initialized = False
        self.loaded_path = None


def create_backend(name: str | None = None) -> AudioBackend:
    """Factoría de backends.

    ``name`` tiene prioridad; si no, se usa ``SYN_AUDIO_BACKEND``; si no,
    «auto» (pygame real, con error claro si no está instalado).
    """
    chosen = (name or os.environ.get("SYN_AUDIO_BACKEND") or "auto").strip().casefold()
    if chosen in ("", "auto", "pygame"):
        return PygameBackend()
    if chosen == "dummy":
        return DummyBackend()
    raise AudioError(
        f"Backend de audio desconocido: {chosen!r}. "
        f"Valores válidos: {', '.join(AUDIO_BACKENDS)}."
    )
