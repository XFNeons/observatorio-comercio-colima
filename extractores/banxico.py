"""INPC general (Banxico SIE, serie SP1) para llevar ingresos y precios a pesos reales.

El token va en el encabezado Bmx-Token (nunca en la URL) y se lee del secret BANXICO_TOKEN.
Uso (desde la raíz):  python -m extractores.banxico
"""
from __future__ import annotations

import argparse
import datetime as dt
import logging
import os
import sys

from .base import CONFIG, ExtractorEtico, bitacora, guardar_bronce

F = CONFIG["fuentes"]["banxico"]
log = logging.getLogger("extractores")


def leer_token() -> str | None:
    t = os.getenv(F["token_env"], "").strip().strip('"').strip("'")
    return t or None


def capturar(corrida: str = "") -> list[dict]:
    token = leer_token()
    if not token:
        log.warning("Falta %s: se omite Banxico", F["token_env"])
        return []
    ex = ExtractorEtico()
    filas = []
    for s in F["series"]:
        url = F["base_url"].format(id=s["id"], inicio=F["fecha_inicio"], fin=dt.date.today().isoformat())
        with bitacora(f"banxico_{s['clave']}", corrida, token) as est:
            r = ex.get(url, headers={"Bmx-Token": token, "Accept": "application/json"})
            resp = r.json()
            datos = resp["bmx"]["series"][0]["datos"]
            if not datos:
                raise ValueError("Banxico devolvió la serie sin datos")
            fila = guardar_bronce("banxico", s["clave"], resp, url, {"registros": len(datos), "serie": s["id"]},
                                  secreto=token)
            est.update(registros=len(datos), nuevos=int(fila["resultado"] == "nuevo"))
            filas.append(fila)
    return filas


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--corrida", default="")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    capturar(a.corrida)
    return 0


if __name__ == "__main__":
    sys.exit(main())
