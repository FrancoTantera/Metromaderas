"""Metromaderas: la portada con usuario y contraseña, del lado del servidor del taller (web/app.py).

Administración ve todo; Taller no lee ni escribe presupuestos ni clientes; sin entrar no se lee nada; mientras no hay
ningún usuario, entra cualquiera y el primero que se crea es de administración."""
import json

import pytest
from fastapi.testclient import TestClient

from web import app as appmod


@pytest.fixture
def mm(tmp_path, monkeypatch):
    monkeypatch.setattr(appmod, "MM_DATA", tmp_path)
    monkeypatch.setattr(appmod, "MM_SESIONES", {})
    monkeypatch.setattr(appmod.asyncio, "sleep", lambda s: _nada())    # la espera ante una clave mala, sin esperar
    return tmp_path


async def _nada():
    return None


def cliente():
    return TestClient(appmod.app)


def test_sin_usuarios_entra_cualquiera_y_el_primero_es_admin(mm):
    c = cliente()
    assert c.get("/api/mm/acceso").json()["usuarios"] is False
    assert c.get("/api/mm/presus").status_code == 200
    r = c.post("/api/mm/usuarios", json={"usuario": "Franco", "clave": "clave1", "rol": "taller"})
    assert r.status_code == 200 and r.json()["rol"] == "admin"          # el primero siempre es de administración
    a = c.get("/api/mm/acceso").json()
    assert a["usuario"] == "Franco" and a["rol"] == "admin"             # y quien lo crea queda adentro
    guardado = json.loads((mm / "usuarios.json").read_text())
    assert "clave1" not in json.dumps(guardado)                         # cifrada, nunca la contraseña


def test_roles_y_sesiones(mm):
    admin = cliente()
    admin.post("/api/mm/usuarios", json={"usuario": "Franco", "clave": "clave1"})
    assert admin.put("/api/mm/presus", json={"p1": {"total": 100}}).status_code == 200
    assert admin.put("/api/mm/projs", json={"j1": {"nombre": "Bajo mesada", "doc": {"total": 100}}}).status_code == 200
    assert admin.post("/api/mm/usuarios", json={"usuario": "Juan", "clave": "taller1", "rol": "taller"}).status_code == 200

    nadie = cliente()
    for k in ("cfg", "projs", "presus", "clientes", "gastos"):
        assert nadie.get(f"/api/mm/{k}").status_code == 401, k
    assert nadie.post("/api/mm/usuarios", json={"usuario": "yo", "clave": "1234", "rol": "admin"}).status_code == 403
    assert nadie.post("/api/mm/entrar", json={"usuario": "juan", "clave": "mal"}).status_code == 403

    taller = cliente()
    r = taller.post("/api/mm/entrar", json={"usuario": "JUAN", "clave": "taller1"})   # el nombre sin mayúsculas
    assert r.status_code == 200 and r.json()["rol"] == "taller"
    assert taller.get("/api/mm/presus").status_code == 403
    assert taller.get("/api/mm/clientes").status_code == 403
    assert taller.get("/api/mm/gastos").status_code == 403                # los gastos tampoco
    assert taller.get("/api/mm/usuarios").status_code == 403
    assert taller.get("/api/mm/projs").json()["j1"]["doc"] is None      # el trabajo sí, su presupuesto no
    taller.put("/api/mm/projs", json={"j1": {"nombre": "Bajo mesada 2", "doc": None}})
    assert admin.get("/api/mm/projs").json()["j1"]["doc"] == {"total": 100}   # lo que guarda el taller no lo borra

    taller.post("/api/mm/salir")
    assert taller.get("/api/mm/projs").status_code == 401


def test_siempre_queda_un_admin_y_cambiar_la_clave_cierra_sesiones(mm):
    admin = cliente()
    admin.post("/api/mm/usuarios", json={"usuario": "Franco", "clave": "clave1"})
    assert admin.post("/api/mm/usuarios", json={"usuario": "Franco", "clave": "", "rol": "taller"}).status_code == 400
    assert admin.delete("/api/mm/usuarios/franco").status_code == 400
    assert admin.post("/api/mm/usuarios", json={"usuario": "Juan", "clave": "123"}).status_code == 400   # muy corta
    admin.post("/api/mm/usuarios", json={"usuario": "Juan", "clave": "taller1", "rol": "taller"})
    juan = cliente()
    juan.post("/api/mm/entrar", json={"usuario": "juan", "clave": "taller1"})
    admin.post("/api/mm/usuarios", json={"usuario": "Juan", "clave": "otra1", "rol": "taller"})
    assert juan.get("/api/mm/projs").status_code == 401                 # con la clave cambiada, a volver a entrar
    assert admin.post("/api/mm/usuarios", json={"usuario": "Franco", "clave": "nueva1", "rol": "admin"}).status_code == 200
    assert admin.get("/api/mm/presus").status_code == 200               # quien cambia la suya sigue adentro
    assert admin.delete("/api/mm/usuarios/juan").status_code == 200
    assert cliente().post("/api/mm/entrar", json={"usuario": "juan", "clave": "otra1"}).status_code == 403


def test_la_clave_de_la_version_anterior_pasa_a_ser_el_usuario_admin(mm):
    sal = "00" * 16
    (mm / "clave.json").write_text(json.dumps({"sal": sal, "hash": appmod._mm_hash("vieja1", sal)}))
    c = cliente()
    r = c.post("/api/mm/entrar", json={"usuario": "admin", "clave": "vieja1"})
    assert r.status_code == 200 and r.json()["rol"] == "admin"


def test_tres_pcs_no_se_pisan(mm):
    """Cada PC sube su lista entera de trabajos: de cada uno queda el más nuevo y lo que agregó otra PC no se pierde."""
    a, b = cliente(), cliente()
    a.post("/api/mm/usuarios", json={"usuario": "Franco", "clave": "clave1"})
    b.post("/api/mm/entrar", json={"usuario": "franco", "clave": "clave1"})
    a.put("/api/mm/projs", json={"datos": {"j1": {"nombre": "Placard", "fecha": 100}}, "borrados": []})
    b.put("/api/mm/projs", json={"datos": {"j2": {"nombre": "Bajo mesada", "fecha": 150}}, "borrados": []})   # b no tenía j1
    a.put("/api/mm/projs", json={"datos": {"j1": {"nombre": "Placard 2", "fecha": 200}}, "borrados": []})     # a no tenía j2
    b.put("/api/mm/projs", json={"datos": {"j1": {"nombre": "Placard viejo", "fecha": 100}, "j2": {"nombre": "Bajo mesada", "fecha": 150}}, "borrados": []})
    ps = a.get("/api/mm/projs").json()
    assert ps["j1"]["nombre"] == "Placard 2" and ps["j2"]["nombre"] == "Bajo mesada"

    a.put("/api/mm/presus", json={"datos": {"p1": {"total": 100, "abonado": 0, "mod": 10}}, "borrados": []})
    b.put("/api/mm/presus", json={"datos": {"p1": {"total": 100, "abonado": 50, "mod": 20}}, "borrados": []})
    a.put("/api/mm/presus", json={"datos": {"p1": {"total": 100, "abonado": 0, "mod": 10}}, "borrados": []})   # lista vieja
    assert a.get("/api/mm/presus").json()["p1"]["abonado"] == 50
    b.put("/api/mm/presus", json={"datos": {}, "borrados": ["p1"]})
    a.put("/api/mm/presus", json={"datos": {"p1": {"total": 100, "mod": 30}}, "borrados": []})                # no vuelve
    assert "p1" not in a.get("/api/mm/presus").json()

    a.put("/api/mm/cfg", json={"_mod": 50, "x": "nuevo"})
    b.put("/api/mm/cfg", json={"_mod": 40, "x": "viejo"})
    assert a.get("/api/mm/cfg").json()["x"] == "nuevo"
