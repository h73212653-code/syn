"""Máquina de estados de reproducción de SYN.

:class:`Player` concentra la lógica de volumen, silencio y estados
(reproduciendo/pausa/parado) y delega el trabajo real en un
:class:`~syn.audio.AudioBackend` intercambiable. Por defecto usa el backend
pygame (SDL); en pruebas y en «--audio-backend dummy» se inyecta el backend
silencioso, de modo que toda la lógica se puede probar sin audio real.
"""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path

from .audio import AudioBackend, AudioError, create_backend
from .transcode import (
    FALLBACK_EXTENSIONS,
    TranscodeError,
    needs_transcode,
    transcode_to_flac,
)


class PlaybackState(StrEnum):
    STOPPED = "stopped"
    PLAYING = "playing"
    PAUSED = "paused"


class PlaybackError(RuntimeError):
    """Error controlado de inicialización o carga de audio."""


class Player:
    """Envoltorio síncrono alrededor de un backend de audio.

    Las operaciones son rápidas y se ejecutan en el hilo de la UI; así
    evitamos condiciones de carrera al cambiar de pista.
    """

    def __init__(
        self, volume: float = 1.0, backend: AudioBackend | None = None
    ) -> None:
        self._backend = backend if backend is not None else create_backend()
        self._volume = max(0.0, min(1.0, volume))
        self._last_volume = self._volume if self._volume > 0 else 1.0
        self._muted = False
        self._initialized = False
        self._current: Path | None = None
        self._state = PlaybackState.STOPPED

    @property
    def backend(self) -> AudioBackend:
        """Motor de audio subyacente (inyectable para pruebas)."""
        return self._backend

    @property
    def state(self) -> PlaybackState:
        return self._state

    @property
    def volume(self) -> float:
        """Volumen recordado, entre 0.0 y 1.0."""
        return self._volume

    @property
    def muted(self) -> bool:
        return self._muted

    @property
    def effective_volume(self) -> float:
        return 0.0 if self._muted else self._volume

    @property
    def current(self) -> Path | None:
        return self._current

    @property
    def initialized(self) -> bool:
        return self._initialized

    def _ensure_initialized(self) -> None:
        if self._initialized:
            return
        try:
            self._backend.initialize()
        except AudioError as exc:
            raise PlaybackError(str(exc)) from exc
        self._initialized = True
        self._apply_volume()

    def _apply_volume(self) -> None:
        if not self._initialized:
            return
        try:
            self._backend.set_volume(self.effective_volume)
        except AudioError:
            pass

    def _safe_stop(self) -> None:
        try:
            self._backend.stop()
        except AudioError:
            pass

    def set_volume(self, value: float) -> float:
        """Fija el volumen (0.0–1.0). Desmutea si se sube el volumen."""
        self._volume = max(0.0, min(1.0, value))
        if self._volume > 0:
            self._last_volume = self._volume
            self._muted = False
        self._apply_volume()
        return self._volume

    def change_volume(self, delta: float) -> float:
        return self.set_volume(self._volume + delta)

    def toggle_mute(self) -> bool:
        """Silencia o restaura el volumen anterior. Devuelve si está muteado."""
        self._muted = not self._muted
        if not self._muted and self._volume <= 0:
            self._volume = self._last_volume
        self._apply_volume()
        return self._muted

    def play(self, path: Path) -> None:
        """Carga y reproduce una pista desde el principio."""
        self._ensure_initialized()
        self._state = PlaybackState.STOPPED
        self._current = None

        try:
            source = path
            if needs_transcode(path):
                source = transcode_to_flac(path)
            try:
                self._backend.load(str(source))
            except AudioError:
                # Opus suele sonar directo, pero si la build de SDL_mixer no
                # lo trae, se decodifica a FLAC y se reintenta.
                if source is not path or path.suffix.lower() not in FALLBACK_EXTENSIONS:
                    raise
                source = transcode_to_flac(path)
                self._backend.load(str(source))
            self._apply_volume()
            self._backend.play()
        except TranscodeError as exc:
            self._safe_stop()
            raise PlaybackError(str(exc)) from exc
        except Exception as exc:
            self._safe_stop()
            message = str(exc) or exc.__class__.__name__
            raise PlaybackError(
                f"No se pudo reproducir «{path.name}»: {message}"
            ) from exc

        self._current = path
        self._state = PlaybackState.PLAYING

    def toggle_pause(self) -> PlaybackState:
        """Pausa o reanuda. Devuelve el estado resultante."""
        if self._current is None:
            return PlaybackState.STOPPED
        try:
            if self._state is PlaybackState.PLAYING:
                self._backend.pause()
                self._state = PlaybackState.PAUSED
            elif self._state is PlaybackState.PAUSED:
                self._backend.unpause()
                self._state = PlaybackState.PLAYING
        except AudioError:
            self._state = PlaybackState.STOPPED
        return self._state

    def stop(self) -> None:
        if self._initialized:
            self._safe_stop()
        self._state = PlaybackState.STOPPED
        self._current = None

    def position(self) -> float:
        """Segundos transcurridos de la pista actual."""
        if not self._initialized or self._current is None:
            return 0.0
        try:
            milliseconds = self._backend.position_ms()
        except AudioError:
            return 0.0
        return max(0.0, milliseconds / 1000.0)

    def finished(self) -> bool:
        """True solo si la pista estaba sonando y llegó al final."""
        if (
            not self._initialized
            or self._current is None
            or self._state is not PlaybackState.PLAYING
        ):
            return False
        try:
            return not self._backend.is_busy()
        except AudioError:
            return False

    def shutdown(self) -> None:
        """Detiene la música y libera el dispositivo de audio."""
        if not self._initialized:
            return
        try:
            self._backend.quit()
        except AudioError:
            pass
        self._initialized = False
        self._current = None
        self._state = PlaybackState.STOPPED
