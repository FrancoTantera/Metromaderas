"""Metromaderas: la portada con usuario y contraseña, del lado del servidor del taller (web/app.py).

Tres cuentas fijas: Administración ve todos los datos; CNC no lee ni escribe presupuestos, clientes ni gastos; Franco
(oculta) ve todo; sin entrar no se lee nada."""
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


@pytest.fixture
def cuentas(mm, monkeypatch):
    """Las tres cuentas con contraseñas de prueba (las de verdad no están en el repositorio, sólo su huella)."""
    def cuenta(nombre, rol, clave):
        sal = "ab" * 8
        return {"nombre": nombre, "rol": rol, "sal": sal, "hash": appmod._mm_hash(clave, sal)}
    monkeypatch.setattr(appmod, "MM_CUENTAS", {"administracion": cuenta("Administración", "admin", "pa"),
                                               "cnc": cuenta("CNC", "taller", "pc"), "franco": {**cuenta("Franco", "todo", "pf"), "oculta": True}})


def entra(c, usuario, clave):
    r = c.post("/api/mm/entrar", json={"usuario": usuario, "clave": clave})
    assert r.status_code == 200, r.text
    return r.json()


def test_cuentas_fijas_y_roles(cuentas):
    nadie = cliente()
    for k in ("cfg", "projs", "presus", "clientes", "gastos"):
        assert nadie.get(f"/api/mm/{k}").status_code == 401, k
    assert nadie.post("/api/mm/entrar", json={"usuario": "Administracion", "clave": "mal"}).status_code == 403
    assert nadie.post("/api/mm/usuarios", json={"usuario": "yo", "clave": "1234", "rol": "admin"}).status_code == 400

    admin = cliente()
    assert entra(admin, "ADMINISTRACIÓN", "pa")["rol"] == "admin"            # sin importar mayúsculas ni tildes
    assert admin.put("/api/mm/presus", json={"p1": {"total": 100}}).status_code == 200
    assert admin.put("/api/mm/projs", json={"j1": {"nombre": "Bajo mesada", "doc": {"total": 100}}}).status_code == 200
    assert admin.post("/api/mm/usuarios", json={"usuario": "Juan", "clave": "taller1"}).status_code == 400   # son fijas
    assert admin.delete("/api/mm/usuarios/cnc").status_code == 400

    cnc = cliente()
    assert entra(cnc, "cnc", "pc")["rol"] == "taller"
    for k in ("presus", "clientes", "gastos", "usuarios"):
        assert cnc.get(f"/api/mm/{k}").status_code == 403, k
    assert cnc.get("/api/mm/projs").json()["j1"]["doc"] is None             # el trabajo sí, su presupuesto no
    cnc.put("/api/mm/projs", json={"j1": {"nombre": "Bajo mesada 2", "doc": None}})
    assert admin.get("/api/mm/projs").json()["j1"]["doc"] == {"total": 100}   # lo que guarda el CNC no lo borra

    franco = cliente()                                                      # la oculta: se entra por cualquiera de las otras dos
    assert entra(franco, "Administración", "pf")["rol"] == "todo"
    assert entra(cliente(), "CNC", "pf")["usuario"] == "Franco"
    assert [u["usuario"] for u in franco.get("/api/mm/usuarios").json()] == ["Administración", "CNC"]   # y no figura
    assert "Franco" not in nadie.get("/api/mm/acceso").text
    assert franco.get("/api/mm/presus").status_code == 200                  # las dos partes: ve todo
    assert franco.get("/api/mm/acceso").json()["admin"] is True

    cnc.post("/api/mm/salir")
    assert cnc.get("/api/mm/projs").status_code == 401


def test_la_sesion_dura_lo_que_el_navegador(cuentas):
    r = cliente().post("/api/mm/entrar", json={"usuario": "cnc", "clave": "pc"})
    galleta = r.headers["set-cookie"].lower()
    assert "max-age" not in galleta and "expires" not in galleta


def test_la_web_y_el_taller_usan_la_misma_huella():
    """mm-login.js (versión web) guarda la misma sal y huella que web/app.py, en base64."""
    import base64
    from pathlib import Path
    js = (Path(__file__).parent.parent / "web/static/mm-login.js").read_text(encoding="utf-8")
    for u in appmod.MM_CUENTAS.values():
        assert base64.b64encode(bytes.fromhex(u["sal"])).decode() in js, u["nombre"]
        assert base64.b64encode(bytes.fromhex(u["hash"])).decode() in js, u["nombre"]


def test_tres_pcs_no_se_pisan(cuentas):
    """Cada PC sube su lista entera de trabajos: de cada uno queda el más nuevo y lo que agregó otra PC no se pierde."""
    a, b = cliente(), cliente()
    entra(a, "Administracion", "pa")
    entra(b, "Franco", "pf")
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
