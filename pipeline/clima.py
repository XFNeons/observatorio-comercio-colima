"""Clima: bronce (Open-Meteo) → puerta de calidad → plata → oro.

Integra la captura histórica (archivo ERA5) con las capturas diarias. Si un mismo día aparece en
varias capturas, gana el dato observado más reciente; los días de pronóstico (fecha posterior a la
captura) nunca pasan a plata. Cada día de plata guarda de qué archivo bronce viene.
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

VARIABLES = {"temperature_2m_max": "temp_max_c", "temperature_2m_min": "temp_min_c",
             "apparent_temperature_max": "sensacion_max_c", "precipitation_sum": "lluvia_mm",
             "precipitation_hours": "horas_lluvia", "relative_humidity_2m_mean": "humedad_pct"}

ESQUEMA = pa.DataFrameSchema(
    {
        "fecha": pa.Column("datetime64[ns]", nullable=False, unique=True),
        "temp_max_c": pa.Column(float, pa.Check.in_range(0, 50), nullable=True),
        "temp_min_c": pa.Column(float, pa.Check.in_range(-5, 40), nullable=True),
        "sensacion_max_c": pa.Column(float, pa.Check.in_range(-5, 60), nullable=True),
        "lluvia_mm": pa.Column(float, pa.Check.in_range(0, 500), nullable=True),
        "horas_lluvia": pa.Column(float, pa.Check.in_range(0, 24), nullable=True),
        "humedad_pct": pa.Column(float, pa.Check.in_range(0, 100), nullable=True),
        "archivo_bronce": pa.Column(str, nullable=False),
        "capturado_utc": pa.Column(str, nullable=False),
    },
    checks=[pa.Check(lambda d: d["temp_min_c"].isna() | d["temp_max_c"].isna() | (d["temp_min_c"] <= d["temp_max_c"]),
                     name="min_menor_que_max")],
    coerce=True, strict=True, name="puerta_clima",
)


def leer_bronce() -> pd.DataFrame:
    partes = []
    for f in sorted(config.BRONCE_CLIMA.rglob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        cap = d["_captura"]
        dia = d["respuesta"]["daily"]
        df = pd.DataFrame({"fecha": pd.to_datetime(dia["time"]), **{n: dia.get(v) for v, n in VARIABLES.items()}})
        capturado = pd.Timestamp(cap["capturado_utc"]).tz_convert("America/Mexico_City").tz_localize(None).normalize()
        df = df[df["fecha"] < capturado] if cap.get("modo") == "diario" else df     # solo días ya observados
        partes.append(df.assign(archivo_bronce=str(f.relative_to(config.REPO)), capturado_utc=cap["capturado_utc"]))
    if not partes:
        return pd.DataFrame(columns=["fecha", *VARIABLES.values(), "archivo_bronce", "capturado_utc"])
    return pd.concat(partes, ignore_index=True)


def a_plata(b: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    b = b.dropna(subset=list(VARIABLES.values()), how="all")
    b = b.sort_values(["fecha", "capturado_utc"]).drop_duplicates("fecha", keep="last").reset_index(drop=True)
    for c in VARIABLES.values():
        b[c] = pd.to_numeric(b[c], errors="coerce").astype(float)
    try:
        v = ESQUEMA.validate(b, lazy=True)
        cuar = b.iloc[0:0].assign(motivo="")
    except SchemaErrors as e:
        idx = sorted(e.failure_cases["index"].dropna().astype(int).unique())
        motivos = e.failure_cases.dropna(subset=["index"]).groupby("index")["check"].agg(
            lambda x: " | ".join(dict.fromkeys(map(str, x))))
        cuar = b.loc[idx].assign(motivo=motivos.reindex(idx).values)
        v = ESQUEMA.validate(b.drop(index=idx), lazy=False)
    return v.reset_index(drop=True), cuar, {"dias": int(len(b)), "validos": int(len(v)), "cuarentena": int(len(cuar))}


def oro_mensual(p: pd.DataFrame) -> pd.DataFrame:
    m = p.set_index("fecha").resample("MS").agg(
        temp_max_c=("temp_max_c", "mean"), temp_min_c=("temp_min_c", "mean"), lluvia_mm=("lluvia_mm", "sum"),
        dias_con_lluvia=("lluvia_mm", lambda x: int((x >= 1).sum())), humedad_pct=("humedad_pct", "mean"),
        dias=("temp_max_c", "count"))
    m["mes_completo"] = m["dias"] == m.index.days_in_month
    m.index.name = "mes"
    return m.round(2).reset_index()


def correr() -> dict:
    b = leer_bronce()
    if b.empty:
        return {"disponible": False, "nota": "Sin capturas de clima (python -m extractores.clima --historico)"}
    p, cuar, res = a_plata(b)
    p.to_csv(config.PLATA / "clima_diario.csv", index=False)
    if len(cuar):
        cuar.to_csv(config.CUARENTENA / "cuarentena_clima.csv", index=False)
    oro_mensual(p).to_csv(config.ORO / "clima_mensual.csv", index=False)
    hoy = pd.Timestamp(dt.date.today())
    return {"disponible": True, **res, "desde": str(p["fecha"].min().date()), "hasta": str(p["fecha"].max().date()),
            "dias_de_rezago": int((hoy - p["fecha"].max()).days),
            "completitud_pct": round(100 * float(1 - p[list(VARIABLES.values())].isna().mean().mean()), 2),
            "archivos_bronce": int(b["archivo_bronce"].nunique())}


def unir_diario(d: pd.DataFrame) -> pd.DataFrame:
    """Agrega el clima del día a la tabla diaria del negocio (oro)."""
    ruta = config.PLATA / "clima_diario.csv"
    if not ruta.exists():
        return d
    c = pd.read_csv(ruta, parse_dates=["fecha"])[["fecha", "temp_max_c", "lluvia_mm", "humedad_pct"]]
    out = d.merge(c, on="fecha", how="left")
    out["llovio"] = np.where(out["lluvia_mm"].isna(), np.nan, (out["lluvia_mm"] >= 1).astype(float))
    return out
