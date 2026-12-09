"""Pruebas de punta a punta: extractores con respuestas simuladas y pipeline completo en una carpeta temporal."""
import json
import shutil

import pandas as pd
import pytest

from extractores import banxico, base, denue
from extractores import clima as ext_clima
from pipeline import analisis, config, flujo, generar_ejemplo


class Respuesta:
    def __init__(self, datos):
        self._d = datos

    def json(self):
        return self._d


@pytest.fixture
def repo_tmp(tmp_path, monkeypatch):
    """Copia mínima del repositorio en una carpeta temporal para no tocar los datos reales."""
    monkeypatch.setattr(base, "REPO", tmp_path)
    monkeypatch.setattr(base, "BRONCE", tmp_path / "data" / "bronce")
    monkeypatch.setattr(base, "MANIFIESTO", tmp_path / "data" / "bronce" / "_manifiesto.csv")
    monkeypatch.setattr(base, "BITACORA", tmp_path / "calidad" / "bitacora_captura.csv")
    rutas = {"REPO": tmp_path, "DATOS": tmp_path / "data", "BRONCE": tmp_path / "data" / "bronce",
             "BRONCE_CITAS": tmp_path / "data" / "bronce" / "citas", "PLATA": tmp_path / "data" / "plata",
             "ORO": tmp_path / "data" / "oro", "CUARENTENA": tmp_path / "data" / "cuarentena",
             "REPORTES": tmp_path / "data" / "reportes", "IMG": tmp_path / "docs" / "img",
             "BRONCE_INPC": tmp_path / "data" / "bronce" / "banxico" / "inpc_general_nacional",
             "BRONCE_DENUE": tmp_path / "data" / "bronce" / "denue", "BRONCE_CLIMA": tmp_path / "data" / "bronce" / "clima"}
    for k, v in rutas.items():
        monkeypatch.setattr(config, k, v)
    config.asegurar_carpetas()
    return tmp_path


def _clima_falso(dias):
    variables = config.FUENTES["fuentes"]["clima"]["variables"]
    fechas = pd.date_range(dias[0], dias[1]).strftime("%Y-%m-%d").tolist()
    base_ = {"temperature_2m_max": 30.0, "temperature_2m_min": 18.0, "apparent_temperature_max": 32.0,
             "precipitation_sum": 0.0, "precipitation_hours": 0.0, "relative_humidity_2m_mean": 65.0}
    return {"daily": {"time": fechas, **{v: [base_[v] + (i % 7) for i in range(len(fechas))] for v in variables}}}


def test_extractores_con_respuestas_simuladas(repo_tmp, monkeypatch):
    monkeypatch.setattr(base.ExtractorEtico, "get",
                        lambda self, url, **kw: Respuesta(_clima_falso(("2025-01-01", "2025-06-30"))))
    fila = ext_clima.capturar(historico=True, corrida="t")
    assert fila["resultado"] == "nuevo"

    monkeypatch.setenv("BANXICO_TOKEN", "TOK")
    datos = [{"fecha": f"01/{m:02d}/2025", "dato": str(130 + m)} for m in range(1, 7)]
    monkeypatch.setattr(base.ExtractorEtico, "get",
                        lambda self, url, **kw: Respuesta({"bmx": {"series": [{"idSerie": "SP1", "datos": datos}]}}))
    assert banxico.capturar("t")[0]["resultado"] == "nuevo"

    monkeypatch.setenv("DENUE_TOKEN", "TOKD")
    est = [{"CLEE": f"x{i}", "Nombre": "privado", "Telefono": "312", "Latitud": "19.26", "Longitud": "-103.73",
            "CLASE_ACTIVIDAD_ID": "812110", "Estrato": "0 a 5 personas", "Fecha_Alta": "2020-01"} for i in range(5)]

    def falso_denue(self, url, **kw):
        if "Cuantificar" in url:
            return Respuesta([{"AG": "06", "Total": "50"}])
        return Respuesta(est)

    monkeypatch.setattr(base.ExtractorEtico, "get", falso_denue)
    filas = denue.capturar("t")
    assert len(filas) == 11
    guardado = json.loads((repo_tmp / filas[1]["archivo"]).read_text())
    assert "Nombre" not in guardado["respuesta"][0] and "TOKD" not in json.dumps(guardado)
    bitacora = (repo_tmp / "calidad" / "bitacora_captura.csv").read_text()
    assert bitacora.count("exito") == 13 and "TOK" not in bitacora


def test_sin_token_no_captura(repo_tmp, monkeypatch):
    monkeypatch.delenv("BANXICO_TOKEN", raising=False)
    monkeypatch.delenv("DENUE_TOKEN", raising=False)
    assert banxico.capturar() == [] and denue.capturar() == []


def test_pipeline_y_analisis_de_punta_a_punta(repo_tmp, monkeypatch):
    df = generar_ejemplo.generar("2023-06-01", "2026-05-31", 11)
    monkeypatch.setattr(config, "BRONCE_CITAS", repo_tmp / "data" / "bronce" / "citas")
    generar_ejemplo.escribir_exportaciones(df)
    # INPC y clima simulados en bronce
    monkeypatch.setattr(base.ExtractorEtico, "get",
                        lambda self, url, **kw: Respuesta(_clima_falso(("2023-01-01", "2026-05-31"))))
    ext_clima.capturar(historico=True)
    inpc = {"bmx": {"series": [{"datos": [{"fecha": f.strftime("%d/%m/%Y"), "dato": str(120 + i * 0.4)}
                                           for i, f in enumerate(pd.date_range("2022-01-01", "2026-05-01", freq="MS"))]}]}}
    destino = config.BRONCE_INPC / "a.json"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps({"_captura": {}, "respuesta": inpc}))
    shutil.rmtree(config.BRONCE_DENUE, ignore_errors=True)

    r = flujo.correr(hoy=pd.Timestamp("2026-06-05"))
    assert r["puerta_de_calidad"]["citas_en_cuarentena"] > 0          # los errores sembrados se detectan
    assert r["clima"]["disponible"] and r["clima"]["cuarentena"] == 0
    assert not r["competencia"]["disponible"]
    d = pd.read_csv(config.ORO / "diario.csv")
    assert {"temp_max_c", "lluvia_mm", "llovio"} <= set(d.columns)

    res = analisis.main()
    assert len(res["pronostico"]["ingresos"]) == 6
    assert all(set(x) == {"titulo", "por_que", "que_hacer"} for x in res["recomendaciones"])
    assert (config.IMG / "pronostico_ingresos.png").exists()
