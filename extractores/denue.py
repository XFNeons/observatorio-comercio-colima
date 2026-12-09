"""DENUE (INEGI): salones y clínicas de belleza y peluquerías, SCIAN 812110, en los 10 municipios de Colima.

Minimización de datos: de cada establecimiento solo se guardan clase de actividad, estrato,
coordenadas, AGEB, manzana y fecha de alta. Nombre, razón social, teléfono, correo, sitio web
y domicilio se eliminan ANTES de escribir en bronce.

Uso (desde la raíz, con DENUE_TOKEN):  python -m extractores.denue
"""
from __future__ import annotations

import argparse
import logging
import os
import sys

from .base import CONFIG, ExtractorEtico, bitacora, guardar_bronce

F = CONFIG["fuentes"]["denue"]
log = logging.getLogger("extractores")
ENTIDAD = "06"
MUNICIPIOS = ["001", "002", "003", "004", "005", "006", "007", "008", "009", "010"]
SCIAN = {"sector": "81", "subsector": "812", "rama": "8121", "clase": "812110"}
TAM_PAGINA = 1000
CAMPOS_CONSERVADOS = [
    "CLEE", "Id", "Clase_actividad", "Estrato", "Tipo", "CP", "Ubicacion", "Longitud", "Latitud",
    "AGEB", "Manzana", "CLASE_ACTIVIDAD_ID", "SECTOR_ACTIVIDAD_ID", "SUBSECTOR_ACTIVIDAD_ID",
    "RAMA_ACTIVIDAD_ID", "SUBRAMA_ACTIVIDAD_ID", "Tipo_Asentamiento", "Fecha_Alta", "AreaGeo",
]


def minimizar(registros: list[dict]) -> list[dict]:
    return [{k: r.get(k) for k in CAMPOS_CONSERVADOS} for r in registros]


def _url(metodo: str, *partes, token: str) -> str:
    return "/".join([F["base_url"], metodo, *map(str, partes), token])


def _json(ex: ExtractorEtico, url: str):
    datos = ex.get(url, timeout=180).json()
    return datos if isinstance(datos, list) else []       # sin resultados la API devuelve texto o dict


def capturar(corrida: str = "") -> list[dict]:
    token = os.getenv(F["token_env"], "").strip()
    if not token:
        log.warning("Falta %s: se omite el DENUE", F["token_env"])
        return []
    ex, filas = ExtractorEtico(pausa=2), []
    areas = ",".join([ENTIDAD] + [ENTIDAD + m for m in MUNICIPIOS])
    with bitacora("denue_cuantificar", corrida, token) as est:
        url = _url("Cuantificar", SCIAN["clase"], areas, 0, token=token)
        datos = _json(ex, url)
        filas.append(guardar_bronce("denue", "peluquerias_cuantificar", datos, url,
                                    {"metodo": "Cuantificar", "actividad": SCIAN["clase"], "areas": areas},
                                    secreto=token))
        est.update(registros=len(datos))
    for mun in MUNICIPIOS:
        try:
            with bitacora(f"denue_{ENTIDAD}{mun}", corrida, token) as est:
                registros, inicio = [], 1
                while True:
                    fin = inicio + TAM_PAGINA - 1
                    url = _url("BuscarAreaActEstr", ENTIDAD, mun, 0, 0, 0, SCIAN["sector"], SCIAN["subsector"],
                               SCIAN["rama"], SCIAN["clase"], 0, inicio, fin, 0, 0, token=token)
                    pagina = _json(ex, url)
                    registros += pagina
                    if len(pagina) < TAM_PAGINA:
                        break
                    inicio = fin + 1
                datos = minimizar(registros)
                fila = guardar_bronce("denue", f"peluquerias_{ENTIDAD}{mun}", datos, url,
                                      {"metodo": "BuscarAreaActEstr", "entidad": ENTIDAD, "municipio": mun,
                                       "scian": SCIAN, "campos_conservados": CAMPOS_CONSERVADOS,
                                       "nota_privacidad": "nombre, razón social, contacto y domicilio eliminados"},
                                      secreto=token)
                est.update(registros=len(datos), nuevos=int(fila["resultado"] == "nuevo"))
                filas.append(fila)
        except Exception as e:  # noqa: BLE001 - un municipio que falla no detiene a los demás
            log.error("DENUE %s%s falló: %s", ENTIDAD, mun, str(e).replace(token, "***"))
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
