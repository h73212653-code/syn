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
from collections.abc import Mapping


def _source(env: Mapping[str, str] | None) -> Mapping[str, str]:
    """Entorno a consultar: el inyectado o el real del proceso."""
    return os.environ if env is None else env


def is_kitty(env: Mapping[str, str] | None = None) -> bool:
    """True si parece una ventana de Kitty (o compatible con su protocolo)."""
    source = _source(env)
    if source.get("KITTY_WINDOW_ID"):
        return True
    term = source.get("TERM", "").casefold()
    term_program = source.get("TERM_PROGRAM", "").casefold()
    return "kitty" in term or term_program == "kitty"


def is_ghostty(env: Mapping[str, str] | None = None) -> bool:
    """True si parece Ghostty (también habla el protocolo de gráficos)."""
    return _source(env).get("TERM_PROGRAM", "").casefold() == "ghostty"


def supports_truecolor(env: Mapping[str, str] | None = None) -> bool:
    """True si la terminal anuncia soporte de color verdadero (24 bits)."""
    colorterm = _source(env).get("COLORTERM", "").casefold()
    return colorterm in {"truecolor", "24bit"}


def color_depth(env: Mapping[str, str] | None = None) -> int:
    """Profundidad de color estimada: 24 (verdadero), 8 (256) o 1 (básico)."""
    source = _source(env)
    if supports_truecolor(source):
        return 24
    term = source.get("TERM", "").casefold()
    if "256color" in term:
        return 8
    if term in {"", "dumb", "vt100", "vt102", "linux"}:
        return 1
    return 8


def graphics_protocol(env: Mapping[str, str] | None = None) -> str:
    """Protocolo gráfico de reservas, si se espera alguno.

    Devuelve ``"tgp"`` en Kitty/Ghostty (aunque el sondeo posterior pueda
    fallar y obligar a caer al modo bloques) y ``"none"`` en el resto de
    terminales: en ellas SYN usa siempre dibujo por bloques/color.
    """
    if is_kitty(env) or is_ghostty(env):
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
