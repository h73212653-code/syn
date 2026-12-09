"""Pruebas del punto de entrada (:mod:`syn.__main__`) y de capabilities."""

from __future__ import annotations

import sys

import pytest

import syn.__main__ as main_module
from syn import capabilities


# ------------------------------------------------------------------ CLI
def test_version(capsys):
    with pytest.raises(SystemExit) as excinfo:
        main_module.main(["--version"])
    captured = capsys.readouterr()
    assert excinfo.value.code == 0
    assert "SYN" in captured.out


def test_check_config_valido(capsys):
    codigo = None
    try:
        main_module.main(["--check-config"])
    except SystemExit as excinfo:
        codigo = excinfo.code
    captured = capsys.readouterr()
    assert codigo == 0
    assert "válida" in captured.out


def test_check_config_invalido(user_config, capsys):
    user_config.parent.mkdir(parents=True, exist_ok=True)
    user_config.write_text("music_dir = 3\n", encoding="utf-8")

    codigo = None
    try:
        main_module.main(["--check-config"])
    except SystemExit as excinfo:
        codigo = excinfo.code
    captured = capsys.readouterr()
    assert codigo == 1
    assert "error de configuración" in captured.out


class FakeApp:
    """Sustituye a SynApp: registra cómo se construyó."""

    instance: FakeApp | None = None

    def __init__(self, config) -> None:
        self.config = config
        self.ran = False
        FakeApp.instance = self

    def run(self) -> None:
        self.ran = True


def test_main_construye_app_con_config(monkeypatch):
    import syn.app

    monkeypatch.setattr(syn.app, "SynApp", FakeApp)
    FakeApp.instance = None
    main_module.main(["--game-mode"])
    assert FakeApp.instance is not None
    assert FakeApp.instance.ran
    assert FakeApp.instance.config.game_mode is True


def test_main_controla_keyboard_interrupt(monkeypatch):
    import syn.app

    class RotaApp(FakeApp):
        def run(self):
            raise KeyboardInterrupt

    monkeypatch.setattr(syn.app, "SynApp", RotaApp)
    with pytest.raises(SystemExit) as excinfo:
        main_module.main(["--game-mode"])
    assert excinfo.value.code == 130


def test_main_sin_argumentos_usa_sys_argv(monkeypatch):
    import syn.app

    monkeypatch.setattr(syn.app, "SynApp", FakeApp)
    monkeypatch.setattr(sys, "argv", ["syn", "--game-mode"])
    main_module.main()
    assert FakeApp.instance is not None
    assert FakeApp.instance.config.game_mode is True


# ------------------------------------------------------------------ capabilities
def test_is_kitty_por_variable(monkeypatch):
    monkeypatch.setenv("KITTY_WINDOW_ID", "42")
    assert capabilities.is_kitty()


def test_is_kitty_por_term(monkeypatch):
    monkeypatch.setenv("TERM", "xterm-kitty")
    assert capabilities.is_kitty()


def test_terminalcomun_sin_graficos(monkeypatch):
    monkeypatch.setenv("TERM", "xterm-256color")
    assert not capabilities.is_kitty()
    assert capabilities.graphics_protocol() == "none"


def test_truecolor(monkeypatch):
    monkeypatch.setenv("COLORTERM", "truecolor")
    assert capabilities.supports_truecolor()
    assert capabilities.color_depth() == 24


def test_color_depth_256(monkeypatch):
    monkeypatch.setenv("TERM", "xterm-256color")
    assert capabilities.color_depth() == 8


def test_color_depth_basica(monkeypatch):
    monkeypatch.setenv("TERM", "dumb")
    assert capabilities.color_depth() == 1


def test_describe_incluye_todo(monkeypatch):
    texto = capabilities.describe()
    assert "TERM=" in texto
    assert "truecolor=" in texto
    assert "graficos=" in texto
