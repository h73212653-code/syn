"""Detección ligera de capacidades de la terminal.

SYN está optimizado para Kitty, pero **no lo requiere**: este módulo permite
saber, antes de dibujar, qué puede ofrecer la terminal (protocolo gráfico,
color verdadero) y degradar la interfaz con elegancia en terminales más
sencillas (GNOME Terminal, xterm, Alacritty sin TGP, consola TTY…).

Es importable desde cualquier módulo sin efectos secundarios y no depende de
ninguna librería externa.
"""

from __future__ import annotations

import os
import sys


def is_kitty() -> bool:
    """True si parece una ventana de Kitty (o compatible con su protocolo)."""
    if os.environ.get("KITTY_WINDOW_ID"):
        return True
    term = os.environ.get("TERM", "").casefold()
    term_program = os.environ.get("TERM_PROGRAM", "").casefold()
    return "kitty" in term or term_program == "kitty"


def is_ghostty() -> bool:
    """True si parece Ghostty (también habla el protocolo de gráficos)."""
    return os.environ.get("TERM_PROGRAM", "").casefold() == "ghostty"


def supports_truecolor() -> bool:
    """True si la terminal anuncia soporte de color verdadero (24 bits)."""
    colorterm = os.environ.get("COLORTERM", "").casefold()
    return colorterm in {"truecolor", "24bit"}


def color_depth() -> int:
    """Profundidad de color estimada: 24 (verdadero), 8 (256) o 1 (básico)."""
    if supports_truecolor():
        return 24
    term = os.environ.get("TERM", "").casefold()
    if "256color" in term:
        return 8
    if term in {"", "dumb", "vt100", "vt102", "linux"}:
        return 1
    return 8


def graphics_protocol() -> str:
    """Protocolo gráfico de reservas, si se espera alguno.

    Devuelve ``"tgp"`` en Kitty/Ghostty (aunque el sondeo posterior pueda
    fallar y obligar a caer al modo bloques) y ``"none"`` en el resto de
    terminales: en ellas SYN usa siempre dibujo por bloques/color.
    """
    if is_kitty() or is_ghostty():
        return "tgp"
    return "none"


def is_interactive() -> bool:
    """True si hay una terminal conectada en stdout (no un pipe/redirect)."""
    try:
        return sys.stdout.isatty()
    except (AttributeError, ValueError):  # pragma: no cover
        return False


def describe() -> str:
    """Resumen legible del entorno de terminal (diagnóstico)."""
    parts = [
        f"TERM={os.environ.get('TERM', '(sin definir)')}",
        f"TERM_PROGRAM={os.environ.get('TERM_PROGRAM', '(sin definir)')}",
        f"kitty={is_kitty()}",
        f"truecolor={supports_truecolor()}",
        f"colores≈{color_depth()} bits",
        f"graficos={graphics_protocol()}",
        f"tty={is_interactive()}",
    ]
    return ", ".join(parts)
