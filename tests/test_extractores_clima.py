"""Pruebas de los extractores (sin red) y de la puerta de calidad del clima."""
import csv
import json

import pytest

from extractores import base, denue, smn
from pipeline import clima, config


@pytest.fixture
def bronce_tmp(tmp_path, monkeypatch):
    monkeypatch.setattr(base, "BRONCE", tmp_path / "bronce")
    monkeypatch.setattr(base, "MANIFIESTO", tmp_path / "bronce" / "_manifiesto.csv")
    monkeypatch.setattr(base, "BITACORA", tmp_path / "bitacora.csv")
    monkeypatch.setattr(base, "REPO", tmp_path)
    return tmp_path


def test_guardar_bronce_es_idempotente(bronce_tmp):
    f1 = base.guardar_bronce("clima", "diario", {"a": 1}, "https://x/y?token=SECRETO", secreto="SECRETO")
    f2 = base.guardar_bronce("clima", "diario", {"a": 1}, "https://x/y?token=SECRETO", secreto="SECRETO")
    assert (f1["resultado"], f2["resultado"]) == ("nuevo", "sin_cambios")
    texto = (bronce_tmp / "bronce" / "_manifiesto.csv").read_text()
    assert "SECRETO" not in texto
    guardado = json.loads((bronce_tmp / f1["archivo"]).read_text())
    assert guardado["_captura"]["sha256"] == f1["sha256"] and guardado["respuesta"] == {"a": 1}


def test_bitacora_registra_fallas_sin_secretos(bronce_tmp):
    with pytest.raises(RuntimeError):
        with base.bitacora("denue_06002", "prueba", "TOKEN123"):
            raise RuntimeError("404 for url https://api/x/TOKEN123")
    with base.bitacora("clima_diario", "prueba") as est:
        est["registros"] = 14
    filas = list(csv.DictReader((bronce_tmp / "bitacora.csv").open()))
    assert [f["estado"] for f in filas] == ["falla", "exito"]
    assert "TOKEN123" not in filas[0]["error"] and filas[1]["registros"] == "14"


def test_user_agent_honesto_y_pausa_minima():
    ex = base.ExtractorEtico(pausa=0.2)
    assert ex.pausa >= 1.0
    assert "TDL-Observatorio" in ex.sesion.headers["User-Agent"]


def test_robots_prohibido_detiene(monkeypatch):
    ex = base.ExtractorEtico()
    import urllib.robotparser
    rp = urllib.robotparser.RobotFileParser()
    rp.parse(["User-agent: *", "Disallow: /privado"])
    ex.robots["https://ejemplo.mx"] = rp
    with pytest.raises(PermissionError):
        ex.get("https://ejemplo.mx/privado/datos")


def test_denue_minimiza_datos_personales():
    r = {"CLEE": "1", "Nombre": "Salón X", "Telefono": "312", "Correo_e": "a@b", "Calle": "Juárez",
         "Latitud": "19.2", "Longitud": "-103.7", "CLASE_ACTIVIDAD_ID": "812110"}
    m = denue.minimizar([r])[0]
    assert "Nombre" not in m and "Telefono" not in m and "Calle" not in m
    assert m["CLEE"] == "1" and m["Latitud"] == "19.2"


def registro_smn(fecha, ndia, mun="Villa de Álvarez", **kw):
    r = {"dloc": fecha.replace("-", "") + "T00", "ndia": str(ndia), "nmun": mun, "ides": "6", "tmax": "31.0",
         "tmin": "18.0", "prec": "0.0", "probprec": "10", "cc": "20", "velvien": "8", "desciel": "Despejado"}
    r.update({k: str(v) for k, v in kw.items()})
    return r


def test_smn_decodifica_gzip_y_filtra_colima():
    import gzip
    datos = [registro_smn("2026-12-09", 0), {**registro_smn("2026-12-09", 0), "ides": "14", "nmun": "Guadalajara"}]
    crudo = gzip.compress(json.dumps(datos).encode())
    assert len(smn.filtrar_colima(smn.decodificar(crudo))) == 1


def _bronce_smn(ruta, capturado, registros):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps({"_captura": {"modo": "smn", "capturado_utc": capturado}, "respuesta": registros}))


def test_clima_usa_el_pronostico_de_menor_horizonte(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "BRONCE_CLIMA", tmp_path / "clima")
    monkeypatch.setattr(config, "REPO", tmp_path)
    _bronce_smn(tmp_path / "clima/smn_diario/a.json", "2026-12-08T13:00:00+00:00",
                [registro_smn("2026-12-08", 0), registro_smn("2026-12-09", 1, prec=5)])
    _bronce_smn(tmp_path / "clima/smn_diario/b.json", "2026-12-09T13:00:00+00:00",
                [registro_smn("2026-12-09", 0, prec=2), registro_smn("2026-12-10", 1)])
    p, cuar, res = clima.a_plata(clima.leer_bronce())
    assert len(p) == 3 and res["cuarentena"] == 0
    dia9 = p[p["fecha"] == "2026-12-09"].iloc[0]
    assert dia9["lluvia_mm"] == 2.0 and dia9["horizonte_dias"] == 0


def test_clima_fuera_de_rango_va_a_cuarentena(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "BRONCE_CLIMA", tmp_path / "clima")
    monkeypatch.setattr(config, "REPO", tmp_path)
    _bronce_smn(tmp_path / "clima/smn_diario/a.json", "2026-12-08T13:00:00+00:00",
                [registro_smn("2026-12-08", 0), registro_smn("2026-12-09", 0, tmax=75),
                 registro_smn("2026-12-10", 0, mun="Atlantis")])
    p, cuar, res = clima.a_plata(clima.leer_bronce())
    assert len(p) == 1 and len(cuar) == 2 and cuar["motivo"].str.len().gt(0).all()
