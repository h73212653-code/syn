"""Pruebas del widget de carátula (:mod:`syn.cover_widget`)."""

from __future__ import annotations

import pytest
from PIL import Image
from textual.app import App, ComposeResult
from textual.containers import Container

from syn import cover_widget
from syn.cover_widget import CoverStage, _safe_cell_size


class CoverApp(App):
    def compose(self) -> ComposeResult:
        with Container(id="stage-host"):
            yield CoverStage(id="stage")


# ------------------------------------------------------------ _safe_cell_size
def test_cell_size_normal(monkeypatch):
    monkeypatch.setattr(cover_widget, "get_cell_size", lambda: (9, 18))
    assert _safe_cell_size() == (9, 18)


def test_cell_size_que_falla(monkeypatch):
    def explosion():
        raise RuntimeError("terminal no responde")

    monkeypatch.setattr(cover_widget, "get_cell_size", explosion)
    assert _safe_cell_size() == (10, 20)


def test_cell_size_cero(monkeypatch):
    monkeypatch.setattr(cover_widget, "get_cell_size", lambda: (0, 0))
    assert _safe_cell_size() == (10, 20)


# ----------------------------------------------------------------- CoverStage
@pytest.mark.asyncio
async def test_stage_compose_y_ajuste_inicial():
    app = CoverApp()
    async with app.run_test(size=(60, 30)) as pilot:
        stage = app.query_one("#stage", CoverStage)
        await pilot.pause(0.1)

        # El montaje programa un ajuste: el tamaño quedó calculado.
        assert stage._last_size is not None
        width, height = stage._last_size
        assert width >= 1 and height >= 1


@pytest.mark.asyncio
async def test_set_y_clear_artwork():
    app = CoverApp()
    async with app.run_test(size=(60, 30)) as pilot:
        stage = app.query_one("#stage", CoverStage)
        await pilot.pause(0.1)

        imagen = Image.new("RGB", (50, 50), (10, 20, 30))
        stage.set_artwork(imagen)
        await pilot.pause(0.05)
        assert stage._cover_image.image is imagen

        stage.clear_artwork()
        await pilot.pause(0.05)
        assert stage._cover_image.image is None


@pytest.mark.asyncio
async def test_resize_reajusta():
    app = CoverApp()
    async with app.run_test(size=(40, 20)) as pilot:
        stage = app.query_one("#stage", CoverStage)
        await pilot.pause(0.1)
        primero = stage._last_size

        # Cambia el tamaño de la ventana: el widget debe recalcular.
        await pilot.resize_terminal(80, 40)
        await pilot.pause(0.1)
        assert stage._last_size != primero


@pytest.mark.asyncio
async def test_fit_cover_ignora_tamaños_cero(monkeypatch):
    # Un contenedor aún sin tamaño no debe calcular ni tocar estilos.
    app = CoverApp()
    async with app.run_test(size=(60, 30)):
        stage = app.query_one("#stage", CoverStage)
        monkeypatch.setattr(type(stage), "content_size", property(lambda self: (0, 0)))
        stage._last_size = None
        stage._fit_cover()
        assert stage._last_size is None


@pytest.mark.asyncio
async def test_fit_cover_con_celda_invalida(monkeypatch):
    app = CoverApp()
    async with app.run_test(size=(60, 30)):
        stage = app.query_one("#stage", CoverStage)
        monkeypatch.setattr(cover_widget, "_safe_cell_size", lambda: (0, 20))
        stage._last_size = None
        stage._fit_cover()
        assert stage._last_size is None
