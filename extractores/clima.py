"""Clima diario de la ubicación del negocio (Open-Meteo, sin llave, CC BY 4.0).

Dos modos:
  * diario (por defecto): últimos 7 días observados + 7 de pronóstico, desde la API de pronóstico.
    Es la captura programada que corre sola cada día en GitHub Actions.
  * --historico: serie diaria desde 2016 (archivo ERA5), para tener una serie de más de 36 periodos.

Uso (desde la raíz):  python -m extractores.clima [--historico]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import sys
from pathlib import Path
from urllib.parse import urlencode

from .base import CONFIG, ExtractorEtico, bitacora, guardar_bronce

REPO = Path(__file__).resolve().parents[1]
NEGOCIO = json.loads((REPO / "config" / "negocio.json").read_text(encoding="utf-8"))
F = CONFIG["fuentes"]["clima"]


def url_diaria() -> str:
    u = NEGOCIO["ubicacion"]
    q = {"latitude": u["lat"], "longitude": u["lon"], "daily": ",".join(F["variables"]),
         "timezone": F["zona_horaria"], "past_days": 7, "forecast_days": 7}
    return f"{F['pronostico_url']}?{urlencode(q)}"


def url_historica(fin: dt.date | None = None) -> str:
    u = NEGOCIO["ubicacion"]
    fin = fin or (dt.date.today() - dt.timedelta(days=6))        # el archivo ERA5 tiene ~5 días de rezago
    q = {"latitude": u["lat"], "longitude": u["lon"], "daily": ",".join(F["variables"]),
         "timezone": F["zona_horaria"], "start_date": F["historico_desde"], "end_date": fin.isoformat()}
    return f"{F['historico_url']}?{urlencode(q)}"


def validar(resp: dict) -> int:
    d = resp.get("daily") or {}
    if "time" not in d or not d["time"]:
        raise ValueError(f"Respuesta sin datos diarios: {str(resp)[:200]}")
    faltan = [v for v in F["variables"] if v not in d]
    if faltan:
        raise ValueError(f"Faltan variables {faltan}")
    return len(d["time"])


def capturar(historico: bool = False, corrida: str = "") -> dict:
    clave = "historico" if historico else "diario"
    url = url_historica() if historico else url_diaria()
    with bitacora(f"clima_{clave}", corrida) as est:
        r = ExtractorEtico().get(url, timeout=120)
        resp = r.json()
        n = validar(resp)
        fila = guardar_bronce("clima", clave, resp, url, {"registros": n, "modo": clave,
                                                          "ubicacion": NEGOCIO["ubicacion"]})
        est.update(registros=n, nuevos=int(fila["resultado"] == "nuevo"))
    return fila


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--historico", action="store_true")
    ap.add_argument("--corrida", default="")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    capturar(a.historico, a.corrida)
    return 0


if __name__ == "__main__":
    sys.exit(main())
