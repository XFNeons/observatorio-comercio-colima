"""Carga de las tablas de Oro para el tablero (sin depender de Streamlit, para poder probarlo).

Busca primero los datos reales que escribe el pipeline y, si no existen, los de demostración
(`python -m src.pipeline --demo` en E1/e1 y `python -m src.geo --demo` en E2/e2).
"""
from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
E1 = RAIZ / "E1" / "e1"
E2 = RAIZ / "E2" / "e2"


@dataclass
class Datos:
    modo: str                                   # "real", "demostración" o "sin datos"
    carpeta_e1: Path | None = None
    carpeta_e2: Path | None = None
    panel: pd.DataFrame = field(default_factory=pd.DataFrame)
    entidades: pd.DataFrame = field(default_factory=pd.DataFrame)
    municipios: pd.DataFrame = field(default_factory=pd.DataFrame)
    comparativo: pd.DataFrame = field(default_factory=pd.DataFrame)
    hexagonos: dict | None = None
    cuarentena: pd.DataFrame = field(default_factory=pd.DataFrame)
    reporte: dict = field(default_factory=dict)
    reporte_geo: dict = field(default_factory=dict)


def _elegir(base: Path, archivo: str) -> Path | None:
    for carpeta in (base / "data", base / "data_demo"):
        if (carpeta / archivo).exists():
            return carpeta
    return None


def _csv(p: Path | None, **kw) -> pd.DataFrame:
    return pd.read_csv(p, **kw) if p is not None and p.exists() else pd.DataFrame()


def _json(p: Path | None) -> dict:
    return json.loads(p.read_text(encoding="utf-8")) if p is not None and p.exists() else {}


def cargar() -> Datos:
    c1 = _elegir(E1, "oro/panel_colima_mensual.csv")
    c2 = _elegir(E2, "oro/comercio_municipios.csv")
    if c1 is None and c2 is None:
        return Datos(modo="sin datos")
    reales = [c for c in (c1, c2) if c is not None and c.name == "data"]
    modo = "real" if len(reales) == len([c for c in (c1, c2) if c is not None]) else "demostración"

    d = Datos(modo=modo, carpeta_e1=c1, carpeta_e2=c2)
    if c1 is not None:
        d.panel = _csv(c1 / "oro/panel_colima_mensual.csv", parse_dates=["fecha"])
        d.entidades = _csv(c1 / "oro/panel_entidades.csv", parse_dates=["fecha"])
        d.cuarentena = _csv(c1 / "cuarentena/cuarentena.csv")
        d.reporte = _json(c1 / "reportes/reporte_calidad.json")
    if c2 is not None:
        d.municipios = _csv(c2 / "oro/comercio_municipios.csv", dtype={"cve_mun": str})
        d.comparativo = _csv(c2 / "oro/comparativo_estados.csv")
        d.reporte_geo = _json(c2 / "reportes/reporte_geo.json")
        hexes = c2 / "oro/comercio_hexagonos.geojson"
        d.hexagonos = json.loads(hexes.read_text(encoding="utf-8")) if hexes.exists() else None
    return d


def ultimo_mes(panel: pd.DataFrame) -> dict | None:
    """Mes más reciente con índice de ingresos de Colima."""
    if panel.empty or "ingresos_colima" not in panel:
        return None
    filas = panel.dropna(subset=["ingresos_colima"])
    if filas.empty:
        return None
    u = filas.iloc[-1]
    crec = u.get("ingresos_crec_anual")
    return {"fecha": u["fecha"], "indice": float(u["ingresos_colima"]),
            "crec": None if pd.isna(crec) else float(crec)}


def diseno_factorial(panel: pd.DataFrame) -> pd.DataFrame:
    """Crecimiento anual promedio por temporada × nivel de TIIE (pregunta E2)."""
    cols = {"temporada", "tiie_nivel", "ingresos_crec_anual"}
    if panel.empty or not cols <= set(panel.columns):
        return pd.DataFrame()
    ok = panel.dropna(subset=list(cols))
    return (ok.groupby(["temporada", "tiie_nivel"])["ingresos_crec_anual"]
            .agg(crec_promedio="mean", meses="size").round(2).reset_index())


def motivos_cuarentena(cuarentena: pd.DataFrame) -> pd.DataFrame:
    """Cuántos registros tuvo cada motivo (solo la corrida más reciente)."""
    if cuarentena.empty or "motivo" not in cuarentena:
        return pd.DataFrame(columns=["motivo", "registros"])
    q = cuarentena
    if "corrida_utc" in q:
        q = q[q["corrida_utc"] == q["corrida_utc"].max()]
    return (q["motivo"].astype(str).str.split(r" \| ").explode().value_counts()
            .rename_axis("motivo").reset_index(name="registros"))


def generar_demo() -> list[str]:
    """Corre E1 y E2 en modo demostración. Devuelve los errores, si hubo."""
    errores = []
    for carpeta, modulo in [(E1, "src.pipeline"), (E2, "src.geo")]:
        r = subprocess.run([sys.executable, "-m", modulo, "--demo"], cwd=carpeta, capture_output=True, text=True)
        if r.returncode != 0:
            errores.append(f"{carpeta.relative_to(RAIZ)}: {(r.stderr or r.stdout).strip().splitlines()[-1:]}")
    return errores
