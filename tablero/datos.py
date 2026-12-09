"""Carga de las tablas de Oro de la peluquería para el tablero (sin Streamlit, para poder probarlo)."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

PAQ = Path(__file__).resolve().parents[1]
ORO, REP, CUAR, PLANTILLA = PAQ / "data" / "oro", PAQ / "data" / "reportes", PAQ / "data" / "cuarentena", PAQ / "plantilla"
NEGOCIO = json.loads((PAQ / "config" / "negocio.json").read_text(encoding="utf-8"))


@dataclass
class Datos:
    listo: bool
    mensual: pd.DataFrame = field(default_factory=pd.DataFrame)
    pronostico: pd.DataFrame = field(default_factory=pd.DataFrame)
    dia_hora: pd.DataFrame = field(default_factory=pd.DataFrame)
    personal: pd.DataFrame = field(default_factory=pd.DataFrame)
    servicios: pd.DataFrame = field(default_factory=pd.DataFrame)
    canales: pd.DataFrame = field(default_factory=pd.DataFrame)
    estilistas: pd.DataFrame = field(default_factory=pd.DataFrame)
    celdas: pd.DataFrame = field(default_factory=pd.DataFrame)
    municipios: pd.DataFrame = field(default_factory=pd.DataFrame)
    cuarentena: pd.DataFrame = field(default_factory=pd.DataFrame)
    analisis: dict = field(default_factory=dict)
    pipeline: dict = field(default_factory=dict)


def _csv(nombre: str, fechas=()) -> pd.DataFrame:
    ruta = ORO / nombre
    return pd.read_csv(ruta, parse_dates=list(fechas)) if ruta.exists() else pd.DataFrame()


def cargar() -> Datos:
    if not (ORO / "mensual.csv").exists() or not (REP / "analisis.json").exists():
        return Datos(listo=False)
    c = CUAR / "cuarentena_citas.csv"
    return Datos(
        listo=True,
        mensual=_csv("mensual.csv", ["mes"]),
        pronostico=_csv("pronostico.csv", ["mes"]),
        dia_hora=_csv("dia_hora.csv"),
        personal=_csv("personal_recomendado.csv"),
        servicios=_csv("servicios_mensual.csv", ["mes"]),
        canales=_csv("canales_mensual.csv", ["mes"]),
        estilistas=_csv("estilistas_mensual.csv", ["mes"]),
        celdas=_csv("competencia_celdas.csv"),
        municipios=_csv("competencia_municipios.csv"),
        cuarentena=pd.read_csv(c, dtype=str) if c.exists() else pd.DataFrame(),
        analisis=json.loads((REP / "analisis.json").read_text(encoding="utf-8")),
        pipeline=json.loads((REP / "reporte_pipeline.json").read_text(encoding="utf-8")),
    )


def plantilla() -> bytes:
    return (PLANTILLA / "citas_plantilla.csv").read_bytes()


def kpis(m: pd.DataFrame) -> dict:
    """Últimos 12 meses completos y último mes contra el mismo mes del año anterior."""
    mc = m[m["mes_completo"]].sort_values("mes")
    u12, p12 = mc.iloc[-12:], mc.iloc[-24:-12]
    ult = mc.iloc[-1]
    ant = mc[mc["mes"] == ult["mes"] - pd.DateOffset(years=1)]
    cambio = lambda a, b: None if b in (0, None) or pd.isna(b) else 100 * (a / b - 1)
    return {
        "ingresos_12m": float(u12["ingresos"].sum()),
        "ingresos_12m_cambio": cambio(u12["ingresos"].sum(), p12["ingresos"].sum()) if len(p12) == 12 else None,
        "citas_12m": int(u12["citas_atendidas"].sum()),
        "citas_12m_cambio": cambio(u12["citas_atendidas"].sum(), p12["citas_atendidas"].sum()) if len(p12) == 12 else None,
        "ticket_ultimo": float(ult["ticket_promedio"]),
        "ticket_cambio": cambio(ult["ticket_promedio"], ant["ticket_promedio"].iloc[0]) if len(ant) else None,
        "ocupacion_ultimo": float(ult["ocupacion_pct"]),
        "ocupacion_cambio_pp": float(ult["ocupacion_pct"] - ant["ocupacion_pct"].iloc[0]) if len(ant) else None,
        "mes": ult["mes"],
    }
