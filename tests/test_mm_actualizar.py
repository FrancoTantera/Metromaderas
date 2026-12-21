"""Metromaderas: la actualización sola mientras la app está abierta (web/app.py).

Las sesiones sobreviven un reinicio, la versión se ve en /api/mm/version, el vigía espera a que nadie guarde antes de
reiniciar, y las páginas no quedan guardadas viejas en el navegador."""
import pytest
from fastapi.testclient import TestClient

from web import app as appmod


@pytest.fixture
def mm(tmp_path, monkeypatch):
    monkeypatch.setattr(appmod, "MM_DATA", tmp_path)
    monkeypatch.setattr(appmod, "MM_SESIONES", {})
    monkeypatch.setattr(appmod, "_MM_SES_DE", [None])
    monkeypatch.setattr(appmod, "_mm_entra", lambda u, c: "administracion" if c == "bien" else None)
    return tmp_path


def test_la_sesion_sobrevive_un_reinicio(mm, monkeypatch):
    c = TestClient(appmod.app)
    assert c.post("/api/mm/entrar", json={"usuario": "Administración", "clave": "bien"}).status_code == 200
    assert c.get("/api/mm/acceso").json()["usuario"] == "Administración"
    guardado = (mm / "_sesiones.json").read_text(encoding="utf-8")
    assert c.cookies.get("mm_s") not in guardado          # sólo la huella de la cookie, no la cookie
    # reinicio: la memoria se vacía y se vuelve a leer del disco
    monkeypatch.setattr(appmod, "MM_SESIONES", {})
    monkeypatch.setattr(appmod, "_MM_SES_DE", [None])
    assert c.get("/api/mm/acceso").json()["usuario"] == "Administración"
    c.post("/api/mm/salir")
    monkeypatch.setattr(appmod, "MM_SESIONES", {})
    monkeypatch.setattr(appmod, "_MM_SES_DE", [None])
    assert c.get("/api/mm/acceso").json().get("usuario") is None


def test_version_visible():
    j = TestClient(appmod.app).get("/api/mm/version").json()
    assert j["version"] and j["nueva"] is False


def test_paginas_sin_cache_vieja():
    c = TestClient(appmod.app)
    for ruta in ("/admin", "/inicio", "/static/mm-login.js"):
        assert c.get(ruta).headers.get("cache-control") == "no-cache", ruta


def test_vigia_espera_que_nadie_guarde(monkeypatch):
    import time
    monkeypatch.setattr(appmod, "MM_NUEVA", {"sha": ""})
    monkeypatch.setattr(appmod, "_mm_version_local", lambda: "vieja")
    monkeypatch.setattr(appmod, "_mm_github_sha", lambda: "nueva")
    esperas = []
    monkeypatch.setattr(time, "sleep", lambda s: esperas.append(s) if len(esperas) < 5 else (_ for _ in ()).throw(StopIteration))
    monkeypatch.setattr(appmod, "MM_ULTIMA_ESCRITURA", [time.time()])      # alguien acaba de guardar
    with pytest.raises(StopIteration):
        appmod._mm_vigia(cada=0, quieto=600, primera=0, salir=lambda: "salio")
    assert appmod.MM_NUEVA["sha"] == "nueva"                               # la vio, pero no se reinició todavía
    esperas.clear()
    monkeypatch.setattr(appmod, "MM_ULTIMA_ESCRITURA", [time.time() - 700])  # hace más de 10 minutos que nadie guarda
    assert appmod._mm_vigia(cada=0, quieto=600, primera=0, salir=lambda: "salio") == "salio"


def test_vigia_sin_internet_sigue(monkeypatch):
    import time
    monkeypatch.setattr(appmod, "MM_NUEVA", {"sha": ""})
    monkeypatch.setattr(appmod, "_mm_version_local", lambda: "vieja")
    def falla():
        raise OSError("sin internet")
    monkeypatch.setattr(appmod, "_mm_github_sha", falla)
    vueltas = []
    monkeypatch.setattr(time, "sleep", lambda s: vueltas.append(s) if len(vueltas) < 3 else (_ for _ in ()).throw(StopIteration))
    with pytest.raises(StopIteration):
        appmod._mm_vigia(cada=0, quieto=0, primera=0, salir=lambda: pytest.fail("no tenía que reiniciarse"))
    assert appmod.MM_NUEVA["sha"] == ""


def test_vigia_solo_con_el_arrancador(monkeypatch):
    arrancados = []
    monkeypatch.setattr(appmod.threading, "Thread", lambda **k: type("T", (), {"start": lambda s: arrancados.append(1)})())
    monkeypatch.delenv("METROMADERAS_AUTOACTUALIZAR", raising=False)
    appmod._mm_vigia_arrancar()
    assert not arrancados
    monkeypatch.setenv("METROMADERAS_AUTOACTUALIZAR", "1")
    monkeypatch.setattr(appmod, "_mm_version_local", lambda: "abc")
    appmod._mm_vigia_arrancar()
    assert arrancados == [1]
