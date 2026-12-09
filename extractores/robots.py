"""Guarda el robots.txt vigente de cada fuente (evidencia del análisis de robots del plan de recopilación).

Uso (desde la raíz):  python -m extractores.robots
"""
from __future__ import annotations

import datetime as dt
import json
import sys
import urllib.robotparser
from urllib.parse import urlparse

import requests

from .base import REPO, UA

RUTAS = {
    "https://api.open-meteo.com": "/v1/forecast",
    "https://archive-api.open-meteo.com": "/v1/archive",
    "https://power.larc.nasa.gov": "/api/temporal/daily/point",
    "https://smn.conagua.gob.mx": "/tools/GUI/webservices/index.php",
    "https://www.banxico.org.mx": "/SieAPIRest/service/v1/series/SP1/datos",
    "https://www.inegi.org.mx": "/app/api/denue/v1/consulta/BuscarAreaActEstr",
}


def main() -> int:
    destino = REPO / "docs" / "robots"
    destino.mkdir(parents=True, exist_ok=True)
    resumen = {"revisado_utc": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"), "sitios": {}}
    for base, ruta in RUTAS.items():
        host = urlparse(base).netloc
        try:
            r = requests.get(base + "/robots.txt", headers={"User-Agent": UA}, timeout=20)
            texto = r.text if r.status_code == 200 else ""
            (destino / f"{host}.txt").write_text(f"# HTTP {r.status_code}\n{texto}", encoding="utf-8")
            rp = urllib.robotparser.RobotFileParser()
            rp.parse(texto.splitlines())
            permitido = True if r.status_code == 404 else rp.can_fetch(UA, base + ruta)
            resumen["sitios"][host] = {"http": r.status_code, "ruta": ruta, "permitido": permitido,
                                       "crawl_delay": rp.crawl_delay(UA)}
        except requests.RequestException as e:
            resumen["sitios"][host] = {"error": str(e)[:200]}
        print(host, resumen["sitios"][host])
    (destino / "resumen.json").write_text(json.dumps(resumen, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
