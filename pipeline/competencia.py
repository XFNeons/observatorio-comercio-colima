"""Competencia: peluquerías y salones de belleza del DENUE alrededor del negocio.

Lee la captura más reciente de cada municipio (Bronce, ya minimizada), la valida, y publica
solo agregados en Oro: conteos por anillo de distancia, por municipio y por celda de ~550 m
(las celdas con menos de 3 establecimientos se suprimen, igual que en E2).
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from . import config

UMBRAL_SUPRESION = 3
CELDA_GRADOS = 0.005          # ≈ 550 m en Colima


def _ultimas(prefijo: str) -> list:
    if not config.BRONCE_DENUE.exists():
        return []
    return [sorted(d.glob("*.json"))[-1] for d in sorted(config.BRONCE_DENUE.glob(f"{prefijo}*"))
            if d.is_dir() and any(d.glob("*.json"))]


def leer_establecimientos() -> pd.DataFrame:
    filas = []
    for f in _ultimas(config.PREFIJO_DENUE + config.ENTIDAD):
        d = json.loads(f.read_text(encoding="utf-8"))
        mun = d["_captura"]["municipio"]
        for r in d["respuesta"]:
            filas.append({**r, "municipio": mun, "archivo_bronce": f"{f.parent.name}/{f.name}"})
    if not filas:
        return pd.DataFrame()
    e = pd.DataFrame(filas)
    e["lat"] = pd.to_numeric(e["Latitud"], errors="coerce")
    e["lon"] = pd.to_numeric(e["Longitud"], errors="coerce")
    e["fecha_alta"] = pd.to_datetime(e["Fecha_Alta"], format="%Y-%m", errors="coerce")
    return e


def conteo_oficial() -> dict:
    f = _ultimas(config.PREFIJO_DENUE + "cuantificar")
    if not f:
        return {}
    d = json.loads(f[0].read_text(encoding="utf-8"))
    return {r["AG"]: int(r["Total"]) for r in d["respuesta"]}


def distancia_m(lat1, lon1, lat2, lon2):
    r = 6_371_000
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dphi, dl = p2 - p1, np.radians(np.asarray(lon2) - lon1)
    a = np.sin(dphi / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * r * np.arcsin(np.sqrt(a))


def validar(e: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Reglas mínimas: clase 812110, coordenadas dentro de Colima continental, sin CLEE repetido."""
    ok_clase = e["CLASE_ACTIVIDAD_ID"].astype(str).eq(config.SCIAN["clase"])
    ok_coord = e["lat"].between(config.LAT_MIN, config.LAT_MAX) & e["lon"].between(config.LON_MIN, config.LON_MAX)
    dup = e.duplicated("CLEE", keep="first")
    motivo = np.select([~ok_clase, ~ok_coord, dup],
                       ["Otra clase de actividad (no es peluquería o salón)", "Coordenadas fuera de Colima continental",
                        "CLEE repetido"], default="")
    e = e.assign(motivo=motivo)
    return e[e["motivo"] == ""].drop(columns="motivo"), e[e["motivo"] != ""]


def correr() -> dict:
    e = leer_establecimientos()
    if e.empty:
        return {"disponible": False, "nota": "Sin captura del DENUE de peluquerías (requiere DENUE_TOKEN)"}
    validos, fuera = validar(e)
    if len(fuera):
        cuar = fuera[["CLEE", "CLASE_ACTIVIDAD_ID", "municipio", "lat", "lon", "motivo", "archivo_bronce"]]
        cuar.to_csv(config.CUARENTENA / "cuarentena_denue.csv", index=False)
    u = config.NEGOCIO["ubicacion"]
    v = validos.assign(distancia_m=distancia_m(u["lat"], u["lon"], validos["lat"], validos["lon"]))
    hoy = v["fecha_alta"].max()
    v["alta_reciente"] = v["fecha_alta"] >= (hoy - pd.DateOffset(months=24))
    v["micro"] = v["Estrato"].eq(config.ESTRATOS[1])
    v.to_csv(config.PLATA / "denue_peluquerias.csv", index=False,
             columns=["CLEE", "municipio", "Estrato", "Tipo", "lat", "lon", "fecha_alta", "distancia_m",
                      "AGEB", "archivo_bronce"])

    mun = (v.groupby("municipio").agg(establecimientos=("CLEE", "size"), micro_pct=("micro", "mean"),
                                      altas_ultimos_24m=("alta_reciente", "sum")).reset_index())
    mun["micro_pct"] = (mun["micro_pct"] * 100).round(1)
    mun["nombre"] = mun["municipio"].map(config.MUNICIPIOS)
    oficial = conteo_oficial()
    mun["conteo_oficial_cuantificar"] = mun["municipio"].map(lambda m: oficial.get(config.ENTIDAD + m))
    mun.sort_values("establecimientos", ascending=False).to_csv(config.ORO / "competencia_municipios.csv", index=False)

    # celdas agregadas para el mapa (sin puntos individuales)
    celda = v.assign(clat=(v["lat"] / CELDA_GRADOS).round() * CELDA_GRADOS,
                     clon=(v["lon"] / CELDA_GRADOS).round() * CELDA_GRADOS)
    hex_ = celda.groupby(["clat", "clon"]).size().rename("establecimientos").reset_index()
    suprimidas = int((hex_["establecimientos"] < UMBRAL_SUPRESION).sum())
    hex_[hex_["establecimientos"] >= UMBRAL_SUPRESION].round(4).to_csv(config.ORO / "competencia_celdas.csv", index=False)

    anillos = {}
    for r in config.NEGOCIO["radios_competencia_m"]:
        dentro = v[v["distancia_m"] <= r]
        anillos[f"{r}m"] = {"establecimientos": int(len(dentro)),
                            "altas_ultimos_24m": int(dentro["alta_reciente"].sum())}
    propio = v[v["municipio"] == config.NEGOCIO["municipio"]]
    resumen = {
        "disponible": True,
        "establecimientos_estado": int(len(v)),
        "conteo_oficial_estado": oficial.get(config.ENTIDAD),
        "diferencia_vs_oficial_pct": (round(100 * (len(v) / oficial[config.ENTIDAD] - 1), 2)
                                      if oficial.get(config.ENTIDAD) else None),
        "en_cuarentena": int(len(fuera)),
        "municipio_del_negocio": config.MUNICIPIOS[config.NEGOCIO["municipio"]],
        "establecimientos_municipio": int(len(propio)),
        "anillos": anillos,
        "competidor_mas_cercano_m": round(float(v["distancia_m"].min()), 0),
        "micro_pct_estado": round(100 * float(v["micro"].mean()), 1),
        "altas_ultimos_24m_estado": int(v["alta_reciente"].sum()),
        "fecha_alta_mas_reciente": str(hoy.date()) if pd.notna(hoy) else None,
        "celdas_publicadas": int((hex_["establecimientos"] >= UMBRAL_SUPRESION).sum()),
        "celdas_suprimidas": suprimidas,
    }
    pd.DataFrame([{"radio_m": k, **x} for k, x in anillos.items()]).to_csv(config.ORO / "competencia_anillos.csv",
                                                                          index=False)
    return resumen
