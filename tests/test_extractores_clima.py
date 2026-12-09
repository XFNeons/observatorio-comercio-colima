"""Pruebas de los extractores (sin red) y de la puerta de calidad del clima."""
import csv
import json

import pandas as pd
import pytest

from extractores import base, denue
from extractores import clima as ext_clima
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


def test_validar_respuesta_clima():
    variables = config.FUENTES["fuentes"]["clima"]["variables"]
    ok = {"daily": {"time": ["2026-12-01"], **{v: [1.0] for v in variables}}}
    assert ext_clima.validar(ok) == 1
    with pytest.raises(ValueError):
        ext_clima.validar({"daily": {"time": ["2026-12-01"]}})


def _bronce_clima(ruta, modo, capturado, filas):
    variables = config.FUENTES["fuentes"]["clima"]["variables"]
    daily = {"time": [f for f, _ in filas]}
    for v in variables:
        daily[v] = [x.get(v, 20.0) for _, x in filas]
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps({"_captura": {"modo": modo, "capturado_utc": capturado}, "respuesta": {"daily": daily}}))


def test_clima_integra_historico_y_diario_sin_pronosticos(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "BRONCE_CLIMA", tmp_path / "clima")
    monkeypatch.setattr(config, "REPO", tmp_path)
    _bronce_clima(tmp_path / "clima/historico/a.json", "historico", "2026-12-01T12:00:00+00:00",
                  [("2026-11-28", {"precipitation_sum": 0.0}), ("2026-11-29", {"precipitation_sum": 2.0})])
    _bronce_clima(tmp_path / "clima/diario/b.json", "diario", "2026-12-01T14:00:00+00:00",
                  [("2026-11-29", {"precipitation_sum": 3.0}), ("2026-11-30", {}),
                   ("2026-12-01", {}), ("2026-12-05", {})])                 # 01 y 05: aún no observados
    p, cuar, res = clima.a_plata(clima.leer_bronce())
    assert list(p["fecha"].dt.strftime("%m-%d")) == ["11-28", "11-29", "11-30"]
    assert p.loc[p["fecha"] == "2026-11-29", "lluvia_mm"].item() == 3.0       # gana la captura más reciente
    assert res["cuarentena"] == 0


def test_clima_fuera_de_rango_va_a_cuarentena(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "BRONCE_CLIMA", tmp_path / "clima")
    monkeypatch.setattr(config, "REPO", tmp_path)
    _bronce_clima(tmp_path / "clima/historico/a.json", "historico", "2026-12-01T12:00:00+00:00",
                  [("2026-11-28", {}), ("2026-11-29", {"relative_humidity_2m_mean": 140.0})])
    p, cuar, res = clima.a_plata(clima.leer_bronce())
    assert len(p) == 1 and len(cuar) == 1 and cuar["motivo"].str.len().gt(0).all()


def test_mensual_marca_meses_completos():
    p = pd.DataFrame({"fecha": pd.date_range("2026-01-01", "2026-02-10"), "temp_max_c": 30.0, "temp_min_c": 18.0,
                      "lluvia_mm": 0.0, "humedad_pct": 60.0})
    m = clima.oro_mensual(p)
    assert list(m["mes_completo"]) == [True, False]
