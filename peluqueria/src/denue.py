"""Captura ética del DENUE para la competencia: SCIAN 812110 (salones y clínicas de belleza y peluquerías).

Reutiliza el extractor de E2 (robots.txt, reintentos, minimización, manifiesto con SHA-256):
de cada establecimiento solo se guardan clase de actividad, estrato, coordenadas, AGEB,
manzana y fecha de alta; nombre, razón social, teléfono, correo, sitio web y domicilio se
eliminan antes de escribir en Bronce.

Uso (desde la raíz del repo, con la variable DENUE_TOKEN):
    python -m peluqueria.src.denue
    python -m peluqueria.src.denue --dry-run
"""
from __future__ import annotations

import argparse
import logging
import os
import sys
import time

from . import config

sys.path.insert(0, str(config.REPO / "E2" / "e2" / "src"))
import extractor_denue as e2  # noqa: E402  (también agrega E0/src al path)

log = logging.getLogger("denue_peluquerias")
S = config.SCIAN


def capturar_conteos(token: str, headers: dict) -> dict:
    """Conteo oficial (Cuantificar) por municipio: sirve para validar la captura detallada."""
    areas = ",".join([config.ENTIDAD] + [config.ENTIDAD + m for m in config.MUNICIPIOS])
    url = e2._url("Cuantificar", S["clase"], areas, 0, token=token)
    datos = e2._get_json(url, headers)
    payload = {"_captura": {"metodo": "Cuantificar", "actividad": S["clase"], "areas": areas, "estrato": 0},
               "respuesta": datos}
    return e2._guardar(f"{config.PREFIJO_DENUE}cuantificar", payload, url, token, len(datos))


def capturar_establecimientos(token: str, headers: dict) -> list[dict]:
    filas = []
    for mun in config.MUNICIPIOS:
        registros, inicio, ok = [], 1, True
        while True:
            fin = inicio + e2.config.TAM_PAGINA - 1
            url = e2._url("BuscarAreaActEstr", config.ENTIDAD, mun, 0, 0, 0, S["sector"], S["subsector"], S["rama"],
                          S["clase"], 0, inicio, fin, 0, 0, token=token)
            try:
                pagina = e2._get_json(url, headers)
            except Exception as e:  # noqa: BLE001 - un municipio que falla no detiene a los demás
                log.error("[denue/%s%s] falló: %s", config.ENTIDAD, mun, e2.e0.ocultar_token(str(e), token))
                ok = False
                break
            registros += pagina
            time.sleep(e2.config.PAUSA_SEG)
            if len(pagina) < e2.config.TAM_PAGINA:
                break
            inicio = fin + 1
        if not ok:
            continue
        conservados = e2.minimizar(registros)
        payload = {"_captura": {"metodo": "BuscarAreaActEstr", "entidad": config.ENTIDAD, "municipio": mun,
                                "scian": S, "campos_conservados": e2.config.CAMPOS_CONSERVADOS,
                                "nota_privacidad": "nombre, razón social, contacto y domicilio eliminados en la captura"},
                   "respuesta": conservados}
        filas.append(e2._guardar(f"{config.PREFIJO_DENUE}{config.ENTIDAD}{mun}", payload, url, token, len(conservados)))
    return filas


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    cfg = e2.e0.cargar_config()
    headers = {"User-Agent": cfg["user_agent"], "Accept": "application/json"}
    token = os.getenv(e2.config.TOKEN_ENV)
    if a.dry_run:
        log.info("[dry-run] %s", e2._url("BuscarAreaActEstr", config.ENTIDAD, "002", 0, 0, 0, S["sector"],
                                         S["subsector"], S["rama"], S["clase"], 0, 1, 1000, 0, 0, token="***"))
        return 0
    if not token:
        log.warning("Falta %s: se omite la captura del DENUE", e2.config.TOKEN_ENV)
        return 0
    if not e2.e0.robots_permite(e2.config.ROBOTS_INEGI, e2.config.API_DENUE, cfg["user_agent"]):
        log.error("robots.txt prohíbe %s", e2.config.API_DENUE)
        return 1
    try:
        capturar_conteos(token, headers)
    except Exception as e:  # noqa: BLE001
        log.error("Cuantificar falló: %s", e2.e0.ocultar_token(str(e), token))
    capturar_establecimientos(token, headers)
    return 0


if __name__ == "__main__":
    sys.exit(main())
