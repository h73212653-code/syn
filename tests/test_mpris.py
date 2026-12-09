"""Pruebas del servidor MPRIS (:mod:`syn.mpris`).

No se abre ninguna conexión D-Bus: ``MprisServer.start`` se comprueba con el
módulo desactivado y el resto prueba la lógica de estado y de caché de
portadas sobre ``tmp_path``.
"""

from __future__ import annotations

import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from syn import mpris
from syn.mpris import (
    NO_TRACK,
    MprisServer,
    _cover_digest,
    _sniff_extension,
    cached_art_url,
    publish_artwork,
    save_placeholder,
    track_object_path,
)


class FakeTrack:
    def __init__(self, path: Path, title: str = "Cancion") -> None:
        self.path = path
        self.title = title
        self.artist = "Artista"
        self.album = "Album"
        self.duration = 100.0


# ------------------------------------------------------------------ rutas y huellas
def test_track_object_path_es_estable(tmp_path):
    track = FakeTrack(tmp_path / "a.mp3")
    primera = track_object_path(track)
    segunda = track_object_path(FakeTrack(tmp_path / "a.mp3"))
    otra = track_object_path(FakeTrack(tmp_path / "b.mp3"))
    assert primera == segunda
    assert primera != otra
    assert primera.startswith("/org/mpris/MediaPlayer2/Track/")


def test_cover_digest_cambia_con_el_archivo(tmp_path):
    archivo = tmp_path / "a.mp3"
    archivo.write_bytes(b"uno")
    primero = _cover_digest(FakeTrack(archivo))
    archivo.write_bytes(b"dos veces mas largo")
    assert _cover_digest(FakeTrack(archivo)) != primero


def test_cover_digest_archivo_inexistente(tmp_path):
    digest = _cover_digest(FakeTrack(tmp_path / "no-existe.mp3"))
    assert len(digest) == 20


@pytest.mark.parametrize(
    "datos, esperada",
    [
        (b"\xff\xd8\xff\xe0jpeg", "jpg"),
        (b"\x89PNG\r\n\x1a\n", "png"),
        (b"RIFF\x00\x00\x00\x00WEBP", "webp"),
        (b"GIF89a", "gif"),
        (b"BM\x00\x00", "bmp"),
        (b"desconocido", "img"),
    ],
)
def test_sniff_extension(datos, esperada):
    assert _sniff_extension(datos) == esperada


# ------------------------------------------------------------------ caché de portadas
def test_cached_art_url_vacia_si_no_hay_caché(tmp_path):
    track = FakeTrack(tmp_path / "a.mp3")
    assert cached_art_url(track) == ""


def test_cached_art_url_devuelve_lo_que_hay(tmp_path):
    track = FakeTrack(tmp_path / "a.mp3")
    track.path.write_bytes(b"x")
    directorio = tmp_path / "cache" / "syn" / "covers"
    directorio.mkdir(parents=True)
    archivo = directorio / f"{_cover_digest(track)}.png"
    archivo.write_bytes(b"png")

    url = cached_art_url(track)
    assert url.startswith("file://")
    assert url.endswith(".png")


def test_publish_artwork_extrae_y_guarda(tmp_path, monkeypatch):
    import syn.artwork

    track = FakeTrack(tmp_path / "a.mp3")
    track.path.write_bytes(b"x")
    monkeypatch.setattr(
        syn.artwork, "extract_cover_bytes", lambda t: b"\x89PNG\r\n\x1a\nfake"
    )

    url = publish_artwork(track)
    assert url.endswith(".png")

    # La segunda vez usa la caché sin volver a extraer.
    monkeypatch.setattr(
        syn.artwork,
        "extract_cover_bytes",
        lambda t: (_ for _ in ()).throw(AssertionError("no re-extraer")),
    )
    assert publish_artwork(track) == url


def test_publish_artwork_sin_bytes(tmp_path, monkeypatch):
    import syn.artwork

    track = FakeTrack(tmp_path / "a.mp3")
    track.path.write_bytes(b"x")
    monkeypatch.setattr(syn.artwork, "extract_cover_bytes", lambda t: b"")
    assert publish_artwork(track) == ""


class FakeImage:
    def __init__(self) -> None:
        self.saved_to: Path | None = None

    def save(self, path, format=None):  # noqa: A002
        self.saved_to = Path(path)
        self.saved_to.write_bytes(b"png-falso")


def test_save_placeholder(tmp_path):
    track = FakeTrack(tmp_path / "a.mp3")
    image = FakeImage()
    url = save_placeholder(track, image)
    assert url.startswith("file://")
    assert image.saved_to is not None
    assert image.saved_to.is_file()


# ------------------------------------------------------------------ MprisServer
def test_servidor_desactivado_no_arranca():
    server = MprisServer(lambda action, track: None, enabled=False)
    assert server.start() is False


def test_servidor_sin_dbus_no_arranca(monkeypatch):
    monkeypatch.setattr(mpris, "DBUS_AVAILABLE", False)
    server = MprisServer(lambda action, track: None)
    assert server.start() is False


def test_servidor_parar_sin_hilo_no_falla():
    server = MprisServer(lambda action, track: None)
    server.stop()  # no debe lanzar


def test_update_guarda_estado():
    server = MprisServer(lambda action, track: None)
    server.update(
        title="Título",
        artist="Artista",
        album="Álbum",
        length=123.0,
        status="Playing",
        volume=0.5,
        position=10.0,
        has_track=True,
    )
    assert server._title == "Título"
    assert server._artist == "Artista"
    assert server._album == "Álbum"
    assert server._length == 123.0
    assert server._status == "Playing"
    assert server._volume == 0.5


def test_position_extrapola_mientras_suena(monkeypatch):
    class Reloj:
        now = 100.0

        def monotonic(self):
            return self.now

    reloj = Reloj()
    monkeypatch.setattr(mpris.time, "monotonic", reloj.monotonic)

    server = MprisServer(lambda action, track: None)
    server.update(status="Playing", position=10.0, length=60.0)
    server._position_at = reloj.monotonic()
    reloj.now += 5.0
    assert server._current_position() == pytest.approx(15.0)

    # Pausado: la posición deja de avanzar.
    server.update(position=15.0, status="Paused")
    reloj.now += 20.0
    assert server._current_position() == pytest.approx(15.0)

    # Nunca supera la duración.
    server.update(status="Playing", length=12.0)
    server._position_at = reloj.monotonic()
    reloj.now += 100.0
    assert server._current_position() == pytest.approx(12.0)


def test_position_jamas_negativa():
    server = MprisServer(lambda action, track: None)
    server.update(status="Playing", position=-5.0)
    server._position_at = time.monotonic()
    assert server._current_position() == pytest.approx(0.0, abs=0.05)


# ------------------------------------------------------------------ properties
def test_metadata_por_defecto():
    server = MprisServer(lambda action, track: None)
    metadata = server._metadata()
    assert metadata["mpris:trackid"] == ("o", NO_TRACK)
    assert metadata["xesam:title"] == ("s", "SYN")
    assert "xesam:artist" not in metadata


def test_metadata_con_pista():
    server = MprisServer(lambda action, track: None)
    server.update(
        title="Título",
        artist="Artista",
        album="Álbum",
        length=60.5,
        art_url="file:///x.png",
        track_id="/Track/1",
        has_track=True,
    )
    metadata = server._metadata()
    assert metadata["mpris:trackid"] == ("o", "/Track/1")
    assert metadata["xesam:artist"] == ("as", ["Artista"])
    assert metadata["mpris:length"] == ("x", 60_500_000)
    assert metadata["mpris:artUrl"] == ("s", "file:///x.png")


def test_public_props_resumen():
    server = MprisServer(lambda action, track: None)
    server.update(status="Playing", volume=0.4, can_next=True)
    props = server._public_props()
    assert props["PlaybackStatus"] == ("s", "Playing")
    assert props["Volume"] == ("d", 0.4)
    assert props["CanGoNext"] == ("b", True)
    assert props["CanPause"] == ("b", True)
    assert "Position" in props
    # Sin posición: la propiedad no aparece (la usa el bucle de cambios).
    assert "Position" not in server._public_props(include_position=False)


def test_root_props():
    server = MprisServer(lambda action, track: None)
    props = server._root_props()
    assert props["Identity"] == ("s", "SYN")
    assert "audio/mpeg" in props["SupportedMimeTypes"][1]


# ------------------------------------------------------------------ despacho
def test_dispatch_llega_al_callback():
    acciones: list = []
    server = MprisServer(lambda action, value=None: acciones.append((action, value)))
    server._dispatch("next")
    server._dispatch("volume", 0.5)
    assert acciones == [("next", None), ("volume", 0.5)]


def test_dispatch_ignora_errores_del_callback():
    def explosion(action, value=None):
        raise RuntimeError("la interfaz ya cerró")

    server = MprisServer(explosion)
    server._dispatch("next")  # no debe propagar


def test_set_property_volume():
    acciones: list = []
    server = MprisServer(lambda action, value=None: acciones.append((action, value)))
    server._set_property("org.mpris.MediaPlayer2.Player", "Volume", ("d", 0.3))
    assert acciones == [("volume", 0.3)]


def test_set_property_ignorada():
    acciones: list = []
    server = MprisServer(lambda action, value=None: acciones.append((action, value)))
    server._set_property("org.mpris.MediaPlayer2.Player", "Shuffle", ("b", True))
    assert acciones == []


# ------------------------------------------------------------- bucle _serve
class FakeConn:
    """Conexión D-Bus de prueba: graba envíos y produce recepciones."""

    def __init__(self, replies=None, receives=None):
        self.sent: list = []
        self.closed = 0
        self._replies = list(replies or [])
        self._receives = list(receives or [])

    def send(self, message):
        self.sent.append(message)

    def send_and_get_reply(self, message):
        self.sent.append(message)
        return self._replies.pop(0)

    def receive(self, timeout=None):
        item = self._receives.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    def close(self):
        self.closed += 1


@pytest.fixture
def fake_bus(monkeypatch):
    """Neutraliza jeepney: sin conexión real ni mensajes de verdad."""
    estado = SimpleNamespace(request_name_result=1)

    class FakeMessageBus:
        @staticmethod
        def RequestName(name, flags):
            return ("request-name", name)

        @staticmethod
        def ReleaseName(name):
            return ("release-name", name)

    monkeypatch.setattr(mpris, "message_bus", FakeMessageBus)
    monkeypatch.setattr(mpris, "new_signal", lambda *args, **kw: ("signal", args, kw))
    estado.FakeMessageBus = FakeMessageBus
    return estado


def test_serve_sin_sesion_dbus(monkeypatch, fake_bus):
    def explosion(bus=None):
        raise RuntimeError("sin dbus")

    monkeypatch.setattr(mpris, "open_dbus_connection", explosion)
    server = MprisServer(lambda action, track: None)
    server._serve()  # termina sin lanzar


def test_serve_nombre_ocupado(monkeypatch, fake_bus):
    fake_bus.request_name_result = 3  # nombre en uso por otra instancia
    conn = FakeConn(replies=[SimpleNamespace(body=[3])])
    monkeypatch.setattr(mpris, "open_dbus_connection", lambda bus=None: conn)
    server = MprisServer(lambda action, track: None)
    server._serve()
    assert conn.closed == 1  # la conexión se cierra sin publicar nada


def test_serve_request_name_falla(monkeypatch, fake_bus):
    class Rota(FakeConn):
        def send_and_get_reply(self, message):
            raise RuntimeError("el bus rechaza")

    conn = Rota()
    monkeypatch.setattr(mpris, "open_dbus_connection", lambda bus=None: conn)
    server = MprisServer(lambda action, track: None)
    server._serve()
    assert conn.closed == 1


def test_serve_bucle_completo(monkeypatch, fake_bus):
    """Timeout → cambio de propiedades → excepción final → limpieza."""
    server = MprisServer(lambda action, value=None: None)

    conn = FakeConn(replies=[SimpleNamespace(body=[1])])
    pasos = {"n": 0}

    def receive(timeout=None):
        pasos["n"] += 1
        if pasos["n"] == 1:
            raise TimeoutError()  # registra las propiedades base
        if pasos["n"] == 2:
            server.update(title="Nuevo")  # cambia el estado publicado
            raise TimeoutError()  # el bucle nota el cambio y emite
        raise ConnectionError("adiós")  # el bucle termina

    conn.receive = receive
    monkeypatch.setattr(mpris, "open_dbus_connection", lambda bus=None: conn)

    server._serve()

    assert conn.closed == 1
    tipos = [sentencia[0] for sentencia in conn.sent]
    assert "request-name" in tipos
    assert "release-name" in tipos
    assert tipos.count("signal") == 1  # un PropertiesChanged por el cambio


def test_emit_changed_ignora_vacio(monkeypatch, fake_bus):
    conn = FakeConn()
    server = MprisServer(lambda action, track: None)
    server._emit_changed(conn, {})
    assert conn.sent == []


def test_emit_changed_registra_envio(monkeypatch, fake_bus):
    conn = FakeConn()
    server = MprisServer(lambda action, track: None)
    server._emit_changed(conn, {"PlaybackStatus": ("s", "Playing")})
    assert len(conn.sent) == 1
    assert conn.sent[0][0] == "signal"


def test_emit_changed_falla_sin_romper(monkeypatch, fake_bus):
    class Rota(FakeConn):
        def send(self, message):
            raise RuntimeError("conexión caída")

    conn = Rota()
    server = MprisServer(lambda action, track: None)
    server._emit_changed(conn, {"Volume": ("d", 0.5)})  # no lanza


# ----------------------------------------------------------------- _handle
class FakeMessage:
    """Mensaje D-Bus mínimo que entiende ``MprisServer._handle``."""

    def __init__(self, member: str, body=(), interface: str = "iface"):
        fields = {
            mpris.HeaderFields.member: member,
            mpris.HeaderFields.interface: interface,
        }
        self.header = SimpleNamespace(fields=fields)
        self.body = body


def _handle_con_acciones(accion=()):
    acciones: list = []
    server = MprisServer(lambda action, value=None: acciones.append((action, value)))
    return server, acciones


def test_handle_introspect(monkeypatch, fake_bus):
    sent = []
    monkeypatch.setattr(
        mpris, "new_method_return", lambda msg, sig, body: ("return", body)
    )
    server, _ = _handle_con_acciones()
    conn = FakeConn()
    conn.send = lambda msg: sent.append(msg)
    server._handle(conn, FakeMessage("Introspect"))
    assert sent[0][1][0].startswith("<!DOCTYPE node")


def test_handle_get_propiedad(monkeypatch, fake_bus):
    sent = []
    monkeypatch.setattr(
        mpris, "new_method_return", lambda msg, sig, body: ("return", sig, body)
    )
    server, _ = _handle_con_acciones()
    server.update(status="Playing")

    conn = FakeConn()
    conn.send = lambda msg: sent.append(msg)
    server._handle(conn, FakeMessage("Get", (mpris.IFACE_ROOT, "Identity")))
    assert sent[0][2][0] == ("s", "SYN")

    # Propiedad del reproductor (otra interfaz).
    server._handle(conn, FakeMessage("Get", (mpris.IFACE_PLAYER, "Volume")))
    assert sent[1][2][0] == ("d", 1.0)


def test_handle_get_desconocida(monkeypatch, fake_bus):
    errores = []
    monkeypatch.setattr(
        mpris, "new_error", lambda msg, code, text: ("error", code, text)
    )
    server, _ = _handle_con_acciones()
    conn = FakeConn()
    conn.send = lambda msg: errores.append(msg)
    server._handle(conn, FakeMessage("Get", (mpris.IFACE_ROOT, "NoExiste")))
    assert errores[0][1] == "org.freedesktop.DBus.Error.InvalidArgs"


def test_handle_getall(monkeypatch, fake_bus):
    devueltos = []
    monkeypatch.setattr(
        mpris, "new_method_return", lambda msg, sig, body: devueltos.append(body)
    )
    server, _ = _handle_con_acciones()
    server._handle(FakeConn(), FakeMessage("GetAll", (mpris.IFACE_PLAYER,)))
    assert "PlaybackStatus" in devueltos[0][0]


def test_handle_set(monkeypatch, fake_bus):
    acciones: list = []
    server = MprisServer(lambda action, value=None: acciones.append((action, value)))
    monkeypatch.setattr(mpris, "new_method_return", lambda msg, sig, body: None)
    server._handle(
        FakeConn(),
        FakeMessage("Set", (mpris.IFACE_PLAYER, "Volume", ("d", 0.2))),
    )
    assert acciones == [("volume", 0.2)]


@pytest.mark.parametrize(
    "member", ["Play", "Pause", "PlayPause", "Stop", "Next", "Previous"]
)
def test_handle_metodos_de_reproduccion(monkeypatch, fake_bus, member):
    acciones: list = []
    server = MprisServer(lambda action, value=None: acciones.append(action))
    devueltos = []
    monkeypatch.setattr(
        mpris, "new_method_return", lambda msg, sig, body: devueltos.append(sig)
    )
    server._handle(FakeConn(), FakeMessage(member))
    assert devueltos == [""]
    assert acciones == [member.lower()]


def test_handle_raise_quit(monkeypatch, fake_bus):
    devueltos = []
    monkeypatch.setattr(
        mpris, "new_method_return", lambda msg, sig, body: devueltos.append(sig)
    )
    server, _ = _handle_con_acciones()
    server._handle(FakeConn(), FakeMessage("Raise"))
    server._handle(FakeConn(), FakeMessage("Quit"))
    assert devueltos == ["", ""]


def test_handle_seek_ignorados(monkeypatch, fake_bus):
    devueltos = []
    monkeypatch.setattr(
        mpris, "new_method_return", lambda msg, sig, body: devueltos.append(sig)
    )
    server, _ = _handle_con_acciones()
    for member in ("Seek", "SetPosition", "OpenUri"):
        server._handle(FakeConn(), FakeMessage(member, (0,)))
    assert devueltos == ["", "", ""]


def test_handle_metodo_desconocido(monkeypatch, fake_bus):
    errores = []
    monkeypatch.setattr(
        mpris, "new_error", lambda msg, code, text: errores.append((code, text))
    )
    server, _ = _handle_con_acciones()
    server._handle(FakeConn(), FakeMessage("Volar"))
    assert errores[0][0] == "org.freedesktop.DBus.Error.UnknownMethod"


# ------------------------------------------------------------------- parada
def test_stop_hilo_atascado_cierra_conexion():
    server = MprisServer(lambda action, track: None)

    class HiloAtascado:
        def __init__(self):
            self.veces_vivo = 2

        def is_alive(self):
            return self.veces_vivo > 0

        def join(self, timeout=None):
            self.veces_vivo -= 1

    class ConexionTerca:
        def close(self):
            raise RuntimeError("ya no hay conexión")

    hilo = HiloAtascado()
    server._thread = hilo
    server._conn = ConexionTerca()
    server.stop()
    assert server._thread is None
    assert not hilo.is_alive()
