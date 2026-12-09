"""Pruebas de ``syn --doctor``: el sistema real se simula por completo.

Ninguna prueba necesita sonido, terminal gráfica ni FFmpeg de verdad:
todas las sondas (entorno, ``which``, rutas, módulos) se inyectan.
"""

from __future__ import annotations

from pathlib import Path

from syn import doctor
from syn.config import Config


def _sin(clave: str) -> dict[str, str]:
    """El entorno perfecto pero sin una variable concreta."""
    return {k: v for k, v in entorno_perfecto().items() if k != clave}


def entorno_perfecto() -> dict[str, str]:
    return {
        "TERM": "xterm-256color",
        "COLORTERM": "truecolor",
        "PULSE_SERVER": "unix:/run/user/1000/pulse/native",
        "DBUS_SESSION_BUS_ADDRESS": "unix:path=/run/user/1000/bus",
    }


def config_pruebas(tmp_path: Path, **overrides) -> Config:
    base = {
        "music_dir": tmp_path / "Musica",
        "covers": False,
        "game_mode": True,
        "mpris": True,
        "lyrics": False,
        "audio_backend": "dummy",
    }
    base.update(overrides)
    return Config(**base)


def comprobar(
    tmp_path: Path,
    config: Config | None = None,
    poblar: bool = True,
    **sondas,
) -> list[doctor.Check]:
    """``run_checks`` con un sistema «bueno» por defecto y sondas libres."""
    defaults = {
        "env": entorno_perfecto(),
        "which": lambda nombre: "/usr/bin/ffmpeg" if nombre == "ffmpeg" else None,
        "path_exists": lambda ruta: True,
        "module_available": lambda nombre: True,
        "version_info": (3, 12, 3),
        "uid": 1000,
    }
    defaults.update(sondas)
    cfg = config if config is not None else config_pruebas(tmp_path)
    (tmp_path / "Musica").mkdir(exist_ok=True)
    if poblar:
        (tmp_path / "Musica" / "cancion.mp3").write_bytes(b"")
    return doctor.run_checks(cfg, **defaults)


def buscar(checks: list[doctor.Check], nombre: str) -> doctor.Check:
    return next(c for c in checks if c.name.startswith(nombre))


# ------------------------------------------------------------ checks Unidad
def test_entorno_completo_sin_problemas(tmp_path):
    checks = comprobar(tmp_path)
    assert [c.status for c in checks if c.status != doctor.OK] == []


def test_python_antiguo_es_error(tmp_path):
    checks = comprobar(tmp_path, version_info=(3, 9, 18))
    python = buscar(checks, "Python")
    assert python.status == doctor.FAIL
    assert "3.11" in python.fix


def test_sin_pygame_es_error(tmp_path):
    checks = comprobar(tmp_path, module_available=lambda n: n != "pygame")
    motor = buscar(checks, "Motor de audio")
    assert motor.status == doctor.FAIL
    assert "pygame-ce" in motor.fix


def test_sin_ffmpeg_avisa_con_comando(tmp_path):
    checks = comprobar(tmp_path, which=lambda nombre: None)
    ffmpeg = buscar(checks, "FFmpeg")
    assert ffmpeg.status == doctor.WARN
    assert "apt install ffmpeg" in ffmpeg.fix


def test_syn_ffmpeg_apunta_a_ruta_invalida(tmp_path):
    env = {**entorno_perfecto(), "SYN_FFMPEG": "/no/ffmpeg"}
    checks = comprobar(tmp_path, env=env, path_exists=lambda r: r != "/no/ffmpeg")
    ffmpeg = buscar(checks, "FFmpeg")
    assert ffmpeg.status == doctor.WARN
    assert "/no/ffmpeg" in ffmpeg.detail


def test_sin_servidor_de_sonido_avisa(tmp_path):
    env = {k: v for k, v in entorno_perfecto().items() if k != "PULSE_SERVER"}
    checks = comprobar(tmp_path, env=env, path_exists=lambda r: False)
    sonido = buscar(checks, "Servidor de sonido")
    assert sonido.status == doctor.WARN
    assert "pipewire" in sonido.fix.casefold()


def test_alsa_solo_cuenta_como_servidor(tmp_path):
    env = {k: v for k, v in entorno_perfecto().items() if k != "PULSE_SERVER"}
    checks = comprobar(
        tmp_path,
        env=env,
        path_exists=lambda r: r == "/dev/snd",
    )
    assert buscar(checks, "Servidor de sonido").status == doctor.OK


def test_sin_dbus_mpris_se_desactiva(tmp_path):
    env = _sin("DBUS_SESSION_BUS_ADDRESS")
    checks = comprobar(tmp_path, env=env, path_exists=lambda r: False)
    dbus = buscar(checks, "D-Bus")
    assert dbus.status == doctor.WARN
    assert "MPRIS" in dbus.detail


def test_mpris_desactivado_por_configuracion(tmp_path):
    config = config_pruebas(tmp_path, mpris=False)
    env = _sin("DBUS_SESSION_BUS_ADDRESS")
    checks = comprobar(tmp_path, config=config, env=env, path_exists=lambda r: False)
    assert buscar(checks, "D-Bus").status == doctor.OK


def test_terminal_dumb_avisa(tmp_path):
    env = {**entorno_perfecto(), "TERM": "dumb"}
    checks = comprobar(tmp_path, env=env)
    assert buscar(checks, "Terminal").status == doctor.WARN


def test_kitty_anuncia_protocolo_grafico(tmp_path):
    env = {**entorno_perfecto(), "KITTY_WINDOW_ID": "42"}
    config = config_pruebas(tmp_path, covers=True, game_mode=False)
    checks = comprobar(tmp_path, config=config, env=env)
    terminal = buscar(checks, "Terminal")
    assert terminal.status == doctor.OK
    assert "Kitty" in terminal.detail


def test_no_color_se_refleja(tmp_path):
    env = {**entorno_perfecto(), "NO_COLOR": "1"}
    checks = comprobar(tmp_path, env=env)
    assert "NO_COLOR" in buscar(checks, "Terminal").detail


def test_dependencias_opcionales_faltan(tmp_path):
    config = config_pruebas(tmp_path, covers=True, game_mode=False)
    checks = comprobar(
        tmp_path, config=config, module_available=lambda n: n == "pygame"
    )
    assert "syn-tui[covers]" in buscar(checks, "Carátulas").fix
    assert "syn-tui[logo]" in buscar(checks, "Logo").fix
    assert "syn-tui[mpris]" in buscar(checks, "MPRIS").fix


def test_carpeta_de_musica_inexistente_avisa(tmp_path):
    config = config_pruebas(tmp_path, music_dir=tmp_path / "no-existe")
    checks = comprobar(tmp_path, config=config)
    musica = buscar(checks, "Carpeta de música")
    assert musica.status == doctor.WARN
    assert "no-existe" in musica.detail


def test_carpeta_de_musica_vacia_avisa(tmp_path):
    checks = comprobar(tmp_path, poblar=False)
    assert buscar(checks, "Carpeta de música").status == doctor.WARN


# ------------------------------------------------------------------ informe
def test_render_informe_con_soluciones():
    checks = [
        doctor.Check("Python", doctor.OK, "3.12.3 (requiere ≥ 3.11)"),
        doctor.Check(
            "FFmpeg", doctor.WARN, "no se encontró", "sudo apt install ffmpeg"
        ),
    ]
    texto = doctor.render_report(checks)
    assert "✅" in texto and "⚠️" in texto
    assert "sudo apt install ffmpeg" in texto
    assert "1 ok · 1 avisos · 0 errores" in texto
    assert "quedarán limitadas" in texto


def test_render_informe_con_errores():
    checks = [doctor.Check("Python", doctor.FAIL, "3.9")]
    assert "no puede funcionar del todo" in doctor.render_report(checks)


# --------------------------------------------------------------- run_doctor
def test_run_doctor_config_invalida_devuelve_1(user_config, capsys):
    user_config.parent.mkdir(parents=True, exist_ok=True)
    user_config.write_text("music_dir = 3\n", encoding="utf-8")
    assert doctor.run_doctor(["--doctor"]) == 1
    assert "error de configuración" in capsys.readouterr().out


def test_run_doctor_imprime_informe(monkeypatch, capsys):
    monkeypatch.setattr(
        doctor,
        "run_checks",
        lambda config: [doctor.Check("Python", doctor.OK, "3.12.3")],
    )
    assert doctor.run_doctor(["--doctor"]) == 0
    salida = capsys.readouterr().out
    assert "diagnóstico del entorno" in salida
    assert "✅ Python" in salida


def test_run_doctor_devuelve_1_si_hay_errores(monkeypatch):
    monkeypatch.setattr(
        doctor,
        "run_checks",
        lambda config: [doctor.Check("Motor de audio", doctor.FAIL, "sin pygame")],
    )
    assert doctor.run_doctor(["--doctor"]) == 1


def test_main_enruta_doctor(monkeypatch, capsys):
    from syn import __main__ as main_module

    monkeypatch.setattr(doctor, "run_doctor", lambda argv=None: 0)
    codigo = None
    try:
        main_module.main(["--doctor"])
    except SystemExit as excinfo:
        codigo = excinfo.code
    assert codigo == 0
