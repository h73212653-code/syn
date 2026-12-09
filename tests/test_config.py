"""Pruebas de la carga y validación de la configuración."""

from __future__ import annotations

from pathlib import Path

import pytest

from syn import config as config_module
from syn.config import (
    Config,
    ConfigError,
    _truthy,
    check_config,
    describe_config,
    load_config,
)


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


# ------------------------------------------------------------------ valores por defecto
def test_valores_por_defecto(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    config = load_config([])
    assert config.recursive is True
    assert config.covers is True
    assert config.mpris is True
    assert config.lyrics is True
    assert config.offline is False
    assert config.volume == 1.0
    assert config.audio_backend == "auto"
    assert config.game_mode is False
    assert config.theme_index == 0
    assert config.profile is None


def test_carpeta_por_defecto_prefiere_audio(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    (home / "Musica").mkdir()  # existe pero sin audio
    (home / "Music").mkdir()
    (home / "Music" / "cancion.mp3").write_bytes(b"")
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))

    config = load_config([])
    assert config.music_dir == home / "Music"


def test_carpeta_por_defecto_xdg(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    xdg = tmp_path / "xdg-musica"
    xdg.mkdir()
    monkeypatch.setenv("XDG_MUSIC_DIR", str(xdg))
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))

    config = load_config([])
    assert config.music_dir == xdg


def test_carpeta_por_defecto_sin_audio(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: home))

    config = load_config([])
    # Ninguna carpeta existe: devuelve la última candidata sin fallar.
    assert config.music_dir == home / "Music"


# ------------------------------------------------------------------ archivo del usuario
def test_usuario_sobrescribe_repositorio(user_config):
    _write(user_config, 'music_dir = "~/Otra"\nrecursive = false\n')
    config = load_config([])
    assert config.music_dir == Path("~/Otra").expanduser()
    assert config.recursive is False
    assert user_config in config.sources


def test_toml_invalido_da_mensaje_claro(user_config):
    _write(user_config, "esto no es = = toml\n")
    with pytest.raises(ConfigError, match="TOML inválido"):
        load_config([])


def test_archivo_inlegible(user_config):
    _write(user_config, 'music_dir = "x"\n')
    user_config.chmod(0o000)  # sin permisos de lectura
    try:
        # En los contenedores de CI corremos como root y root ignora chmod:
        # si todavía podemos leer el archivo, el caso no aplica.
        try:
            user_config.open("rb").close()
        except OSError:
            pass
        else:
            pytest.skip("root ignora chmod 000 (típico en CI)")
        with pytest.raises(ConfigError):
            load_config([])
    finally:
        user_config.chmod(0o644)


# ---------------------------------------------------------------- validación de claves
def test_clave_desconocida_con_sugerencia(user_config):
    _write(user_config, "volumen = 0.5\n")
    with pytest.raises(ConfigError) as excinfo:
        load_config([])
    mensaje = str(excinfo.value)
    assert "volumen" in mensaje
    assert "¿querías decir «volume»?" in mensaje


def test_clave_desconocida_sin_semejanza(user_config):
    _write(user_config, "zzz = 1\n")
    with pytest.raises(ConfigError, match="clave desconocida «zzz»"):
        load_config([])


def test_tipo_incorrecto_music_dir(user_config):
    _write(user_config, "music_dir = 42\n")
    with pytest.raises(ConfigError, match="«music_dir» debe ser un texto"):
        load_config([])


def test_bool_invalido(user_config):
    _write(user_config, 'covers = "si"\n')
    with pytest.raises(ConfigError, match="«covers» debe ser true o false"):
        load_config([])


def test_theme_index_invalido(user_config):
    _write(user_config, "theme_index = -1\n")
    with pytest.raises(ConfigError, match="«theme_index»"):
        load_config([])
    _write(user_config, "theme_index = true\n")
    with pytest.raises(ConfigError, match="«theme_index»"):
        load_config([])


def test_volume_fuera_de_rango(user_config):
    _write(user_config, "volume = 1.5\n")
    with pytest.raises(ConfigError, match="«volume»"):
        load_config([])


def test_audio_backend_invalido(user_config):
    _write(user_config, 'audio_backend = "vibrations"\n')
    with pytest.raises(ConfigError, match="«audio_backend»"):
        load_config([])


# ------------------------------------------------------------------ perfiles
def test_perfil_por_argumento(user_config):
    _write(
        user_config,
        'music_dir = "~/Base"\n\n[profile.minimo]\nmusic_dir = "~/Mini"\n',
    )
    config = load_config(["--profile", "minimo"])
    assert config.music_dir == Path("~/Mini").expanduser()
    assert config.profile == "minimo"


def test_perfil_inexistente(user_config):
    _write(user_config, "[profile.kitty]\ncovers = true\n")
    with pytest.raises(ConfigError, match="no existe"):
        load_config(["--profile", "fantasma"])


def test_perfil_por_variable_de_entorno(user_config):
    _write(user_config, "[profile.debian]\nrecursive = false\n")
    import os

    os.environ["SYN_PROFILE"] = "debian"
    try:
        config = load_config([])
    finally:
        del os.environ["SYN_PROFILE"]
    assert config.recursive is False
    assert config.profile == "debian"


def test_perfil_kitty_automatico(user_config, monkeypatch):
    _write(user_config, "[profile.kitty]\ncovers = false\n")
    monkeypatch.setenv("KITTY_WINDOW_ID", "123")
    config = load_config([])
    assert config.profile == "kitty"
    assert config.covers is False


def test_perfil_de_distribucion_automatico(user_config, monkeypatch):
    _write(user_config, "[profile.arch]\nvolume = 0.4\n")
    monkeypatch.setattr(config_module, "_detect_distro_profiles", lambda: ["arch"])
    config = load_config([])
    assert config.profile == "arch"
    assert config.volume == pytest.approx(0.4)


def test_perfil_invalido_en_archivo(user_config):
    _write(user_config, "[profile.roto]\nno_es_clave = 1\n")
    with pytest.raises(ConfigError, match="profile"):
        load_config([])


# ------------------------------------------------------------------ entorno y CLI
def test_variables_de_entorno(user_config, monkeypatch):
    monkeypatch.setenv("SYN_GAME_MODE", "1")
    monkeypatch.setenv("SYN_NO_COVERS", "yes")
    monkeypatch.setenv("SYN_NO_MPRIS", "1")
    monkeypatch.setenv("SYN_NO_LYRICS", "true")
    monkeypatch.setenv("SYN_OFFLINE", "on")
    monkeypatch.setenv("SYN_MUSIC_DIR", "~/DelEnv")

    config = load_config([])
    assert config.game_mode is True
    assert config.covers is False
    assert config.mpris is False
    assert config.lyrics is False
    assert config.offline is True
    assert config.music_dir == Path("~/DelEnv").expanduser()


def test_backend_por_entorno_invalido(monkeypatch):
    monkeypatch.setenv("SYN_AUDIO_BACKEND", "midi")
    with pytest.raises(ConfigError, match="SYN_AUDIO_BACKEND"):
        load_config([])


def test_cli_tiene_ultima_palabra(user_config, monkeypatch):
    _write(user_config, "recursive = true\n")
    monkeypatch.setenv("SYN_GAME_MODE", "1")
    config = load_config(["--music-dir", "~/DelCLI", "--no-recursive"])
    assert config.music_dir == Path("~/DelCLI").expanduser()
    assert config.recursive is False
    assert config.game_mode is True  # el entorno sigue valiendo para el resto


def test_game_mode_cli(user_config):
    config = load_config(["--game-mode"])
    assert config.game_mode is True


def test_no_covers_cli(user_config):
    config = load_config(["--no-covers"])
    assert config.covers is False


def test_audio_backend_cli(user_config):
    config = load_config(["--audio-backend", "dummy"])
    assert config.audio_backend == "dummy"


# ------------------------------------------------------------------ descripción y check
def test_lyrics_enabled_combina_lyrics_y_offline():
    base = Config(music_dir=Path("/x"))
    assert base.lyrics_enabled is True
    assert Config(music_dir=Path("/x"), offline=True).lyrics_enabled is False
    assert Config(music_dir=Path("/x"), lyrics=False).lyrics_enabled is False


def test_describe_config_incluye_claves():
    config = Config(music_dir=Path("/x"), profile="minimo")
    texto = describe_config(config)
    for clave in ("music_dir", "recursive", "volume", "audio_backend", "minimo"):
        assert clave in texto
    assert "(ninguno; se usan los valores por defecto)" in texto


def test_check_config_valido(capsys):
    codigo = check_config([])
    captured = capsys.readouterr()
    assert codigo == 0
    assert "válida" in captured.out


def test_check_config_invalido(user_config, capsys):
    _write(user_config, "volume = 9\n")
    codigo = check_config([])
    captured = capsys.readouterr()
    assert codigo == 1
    assert "error de configuración" in captured.out


def test_truthy_variedades():
    assert _truthy("1") and _truthy("TRUE") and _truthy("si") and _truthy("sí")
    assert not _truthy("0")
    assert not _truthy("")
    assert not _truthy(None)
