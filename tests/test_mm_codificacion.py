"""Los datos de Metromaderas con tildes: en Windows una versión anterior los guardaba en cp1252 y leerlos fallaba
("'utf-8' codec can't decode byte 0xf3"). Ahora se guardan en UTF-8 y los viejos se leen igual."""
import json

from web import app as A


def test_lee_json_viejo_de_windows_y_lo_guarda_en_utf8(tmp_path, monkeypatch):
    monkeypatch.setattr(A, "MM_DATA", tmp_path)
    monkeypatch.setattr(A, "_mm_copia_pronto", lambda *a, **k: None)
    (tmp_path / "clientes.json").write_bytes('{"a":{"id":"a","nombre":"Gómez","tel":""}}'.encode("cp1252"))
    datos = A._mm_leer("clientes")
    assert datos["a"]["nombre"] == "Gómez"
    A._mm_escribir("clientes", datos)
    assert json.loads((tmp_path / "clientes.json").read_bytes().decode("utf-8"))["a"]["nombre"] == "Gómez"


def test_utf8_con_tildes(tmp_path, monkeypatch):
    monkeypatch.setattr(A, "MM_DATA", tmp_path)
    monkeypatch.setattr(A, "_mm_copia_pronto", lambda *a, **k: None)
    A._mm_escribir("gastos", {"g": {"detalle": "Sueldo de Sebastián", "monto": 1}})
    assert A._mm_leer("gastos")["g"]["detalle"] == "Sueldo de Sebastián"
