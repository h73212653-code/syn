"""Pruebas del sondeo temprano de la terminal (:mod:`syn.terminal`).

``textual_image`` es una dependencia opcional: se sustituye por un módulo
falso en ``sys.modules`` para probar todas las ramas sin terminal real.
"""

from __future__ import annotations

import logging
import os
import sys
import types

import pytest

from syn import terminal


@pytest.fixture
def fake_textual_image(monkeypatch):
    """Instala un ``textual_image._terminal`` falso y controlable."""

    estado = types.SimpleNamespace(llamadas=0, error=None)

    class CellSize:
        def __init__(self, width, height):
            self.width = width
            self.height = height

    def TerminalCapabilities(cell_size, sixel, tgp):
        return types.SimpleNamespace(cell_size=cell_size, sixel=sixel, tgp=tgp)

    def probe_terminal():
        estado.llamadas += 1
        if estado.error is not None:
            raise estado.error
        probe_terminal._result = types.SimpleNamespace(ok=True)

    # Sin atributo _result: hasattr(probe, "_result") es False y el código
    # de syn.terminal continúa su curso.

    modulo = types.ModuleType("textual_image._terminal")
    modulo.probe_terminal = probe_terminal
    modulo.CellSize = CellSize
    modulo.TerminalCapabilities = TerminalCapabilities

    paquete = types.ModuleType("textual_image")
    paquete._terminal = modulo

    monkeypatch.setitem(sys.modules, "textual_image", paquete)
    monkeypatch.setitem(sys.modules, "textual_image._terminal", modulo)
    return estado


# --------------------------------------------------------- _terminal_columns
def test_columnas_de_la_terminal(monkeypatch):
    monkeypatch.setattr(
        terminal.os,
        "get_terminal_size",
        lambda fd: os.terminal_size((132, 40)),
    )
    assert terminal._terminal_columns() == 132


def test_columnas_sin_terminal(monkeypatch):
    def explosion(fd):
        raise OSError("no es una tty")

    monkeypatch.setattr(terminal.os, "get_terminal_size", explosion)
    assert terminal._terminal_columns() == 0


def test_columnas_sin_stdout(monkeypatch):
    monkeypatch.setattr(terminal.sys, "__stdout__", None)
    assert terminal._terminal_columns() == 0


def test_columnas_espera_el_tamano(monkeypatch):
    # Una pty recién creada puede responder (0, 0) varias veces.
    llamadas = {"n": 0}
    esperas = []

    def siempre_cero(fd):
        llamadas["n"] += 1
        return os.terminal_size((0, 0))

    monkeypatch.setattr(terminal.os, "get_terminal_size", siempre_cero)
    monkeypatch.setattr(terminal.time, "sleep", esperas.append)
    assert terminal._terminal_columns() == 0
    assert llamadas["n"] == 10  # agotó los reintentos
    assert len(esperas) == 10  # una espera por intento fallido


# ------------------------------------------------------- _safe_capabilities
def test_safe_capabilities_tgp_activado(monkeypatch):
    module = types.SimpleNamespace(
        CellSize=lambda w, h: (w, h),
        TerminalCapabilities=lambda **kw: kw,
    )
    monkeypatch.setattr("syn.capabilities.graphics_protocol", lambda: "tgp")
    capacidades = terminal._safe_capabilities(module)
    assert capacidades["tgp"] is True
    assert capacidades["sixel"] is False
    assert capacidades["cell_size"] == terminal._FALLBACK_CELL


def test_safe_capabilities_terminalcomun(monkeypatch):
    module = types.SimpleNamespace(
        CellSize=lambda w, h: (w, h),
        TerminalCapabilities=lambda **kw: kw,
    )
    monkeypatch.setattr("syn.capabilities.graphics_protocol", lambda: "none")
    assert terminal._safe_capabilities(module)["tgp"] is False


# ------------------------------------------------------ prime_terminal_probe
def test_probe_sin_textual_image(monkeypatch):
    monkeypatch.setitem(sys.modules, "textual_image", None)
    terminal.prime_terminal_probe()  # no debe lanzar


def test_probe_no_repite_una_caché_existente(fake_textual_image, monkeypatch):
    modulo = sys.modules["textual_image._terminal"]
    modulo.probe_terminal._result = types.SimpleNamespace(ok=True)
    terminal.prime_terminal_probe()
    assert fake_textual_image.llamadas == 0


def test_probe_sin_tamano_siembra_reserva(fake_textual_image, monkeypatch):
    monkeypatch.setattr(terminal, "_terminal_columns", lambda: 0)
    terminal.prime_terminal_probe()
    assert fake_textual_image.llamadas == 0
    probe = sys.modules["textual_image._terminal"].probe_terminal
    assert probe._result is not None  # sembrado sin sondear


def test_probe_normal_llama_a_la_terminal(fake_textual_image, monkeypatch):
    monkeypatch.setattr(terminal, "_terminal_columns", lambda: 80)
    logger = logging.getLogger("textual_image")
    propagate_antes = logger.propagate
    terminal.prime_terminal_probe()
    assert fake_textual_image.llamadas == 1
    assert sys.modules["textual_image._terminal"].probe_terminal._result.ok
    assert logger.propagate == propagate_antes


def test_probe_exotico_cae_a_reserva(fake_textual_image, monkeypatch):
    monkeypatch.setattr(terminal, "_terminal_columns", lambda: 80)
    fake_textual_image.error = RuntimeError("terminal muda")
    terminal.prime_terminal_probe()
    assert fake_textual_image.llamadas == 1
    probe = sys.modules["textual_image._terminal"].probe_terminal
    assert probe._result is not None  # reservas sembradas tras el fallo
