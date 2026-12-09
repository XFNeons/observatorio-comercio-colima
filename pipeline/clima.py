"""Clima (SMN-CONAGUA): bronce → puerta de calidad → plata → oro.

Cada captura diaria del SMN trae, por municipio, el pronóstico de hoy (ndia = 0) y de los 3 días
siguientes. Para cada municipio y fecha se conserva el pronóstico más cercano a esa fecha (el de
menor horizonte), que es la mejor descripción disponible del clima de ese día. Cada fila de plata
guarda el archivo bronce de donde viene.
"""
from __future__ import annotations

import datetime as dt
import json

import numpy as np
import pandas as pd

try:
    import pandera.pandas as pa
except ImportError:
    import pandera as pa
from pandera.errors import SchemaErrors

from . import config

CAMPOS = {"tmax": "temp_max_c", "tmin": "temp_min_c", "prec": "lluvia_mm", "probprec": "prob_lluvia_pct",
          "cc": "nubosidad_pct", "velvien": "viento_kmh"}
NUMERICAS = list(CAMPOS.values())

ESQUEMA = pa.DataFrameSchema(
    {
        "fecha": pa.Column("datetime64[ns]", nullable=False),
        "municipio": pa.Column(str, pa.Check.isin(list(config.MUNICIPIOS.values())), nullable=False),
        "temp_max_c": pa.Column(float, pa.Check.in_range(0, 50), nullable=False),
        "temp_min_c": pa.Column(float, pa.Check.in_range(-5, 40), nullable=False),
        "lluvia_mm": pa.Column(float, pa.Check.in_range(0, 500), nullable=False),
        "prob_lluvia_pct": pa.Column(float, pa.Check.in_range(0, 100), nullable=True),
        "nubosidad_pct": pa.Column(float, pa.Check.in_range(0, 100), nullable=True),
        "viento_kmh": pa.Column(float, pa.Check.in_range(0, 250), nullable=True),
        "cielo": pa.Column(str, nullable=True),
        "horizonte_dias": pa.Column(int, pa.Check.in_range(0, 3), nullable=False),
        "archivo_bronce": pa.Column(str, nullable=False),
        "capturado_utc": pa.Column(str, nullable=False),
    },
    checks=[pa.Check(lambda d: d["temp_min_c"] <= d["temp_max_c"], name="min_menor_que_max")],
    unique=["fecha", "municipio"], coerce=True, strict=True, name="puerta_clima",
)


def _fecha(dloc: str) -> pd.Timestamp:
    s = str(dloc)
    return pd.to_datetime(s[:8], format="%Y%m%d", errors="coerce") if s[:8].isdigit() else pd.to_datetime(
        s[:10], errors="coerce")


def leer_bronce() -> pd.DataFrame:
    filas = []
    for f in sorted(config.BRONCE_CLIMA.glob("smn_diario/*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        for r in d["respuesta"]:
            filas.append({"fecha": _fecha(r.get("dloc")), "municipio": r.get("nmun"),
                          **{n: r.get(c) for c, n in CAMPOS.items()}, "cielo": r.get("desciel"),
                          "horizonte_dias": r.get("ndia"), "archivo_bronce": str(f.relative_to(config.REPO)),
                          "capturado_utc": d["_captura"]["capturado_utc"]})
    return pd.DataFrame(filas, columns=["fecha", "municipio", *NUMERICAS, "cielo", "horizonte_dias", "archivo_bronce",
                                        "capturado_utc"])


def a_plata(b: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    b = b.copy()
    for c in NUMERICAS + ["horizonte_dias"]:
        b[c] = pd.to_numeric(b[c], errors="coerce")
    # por municipio y fecha: el pronóstico de menor horizonte y, a igual horizonte, la captura más reciente
    b = (b.sort_values(["fecha", "municipio", "horizonte_dias", "capturado_utc"], ascending=[True, True, True, False])
         .drop_duplicates(["fecha", "municipio"], keep="first").reset_index(drop=True))
    if b.empty:
        return b, b.assign(motivo=""), {"dias": 0, "validos": 0, "cuarentena": 0}
    try:
        v = ESQUEMA.validate(b, lazy=True)
        cuar = b.iloc[0:0].assign(motivo="")
    except SchemaErrors as e:
        fc = e.failure_cases.dropna(subset=["index"])
        idx = sorted(fc["index"].astype(int).unique())
        motivos = fc.groupby("index")["check"].agg(lambda x: " | ".join(dict.fromkeys(map(str, x))))
        cuar = b.loc[idx].assign(motivo=motivos.reindex(idx).values)
        v = ESQUEMA.validate(b.drop(index=idx), lazy=False)
    return (v.reset_index(drop=True), cuar,
            {"registros": int(len(b)), "validos": int(len(v)), "cuarentena": int(len(cuar))})


def correr() -> dict:
    b = leer_bronce()
    if b.empty:
        return {"disponible": False, "nota": "Sin capturas del SMN (python -m extractores.smn)"}
    p, cuar, res = a_plata(b)
    p.to_csv(config.PLATA / "clima_diario.csv", index=False)
    if len(cuar):
        cuar.to_csv(config.CUARENTENA / "cuarentena_clima.csv", index=False)
    propio = p[p["municipio"] == config.MUNICIPIOS[config.NEGOCIO["municipio"]]]
    propio.to_csv(config.ORO / "clima_negocio.csv", index=False)
    hoy = pd.Timestamp(dt.date.today())
    return {"disponible": True, **res, "desde": str(p["fecha"].min().date()), "hasta": str(p["fecha"].max().date()),
            "dias_observados": int((propio["fecha"] <= hoy).sum()), "archivos_bronce": int(b["archivo_bronce"].nunique()),
            "completitud_pct": round(100 * float(1 - p[NUMERICAS].isna().mean().mean()), 2)}


def unir_diario(d: pd.DataFrame) -> pd.DataFrame:
    """Agrega el clima del municipio del negocio a la tabla diaria (oro)."""
    ruta = config.ORO / "clima_negocio.csv"
    if not ruta.exists():
        return d
    c = pd.read_csv(ruta, parse_dates=["fecha"])[["fecha", "temp_max_c", "lluvia_mm", "prob_lluvia_pct"]]
    out = d.merge(c, on="fecha", how="left")
    out["llovio"] = np.where(out["lluvia_mm"].isna(), np.nan, (out["lluvia_mm"] >= 1).astype(float))
    return out
