"""Pronóstico diario por municipio del Servicio Meteorológico Nacional (CONAGUA), servicio web oficial.

Sustituye a Open-Meteo y NASA POWER: el robots.txt de esas APIs prohíbe todo acceso automatizado
(evidencia en docs/robots/), y la regla del proyecto es buscar otra fuente.

El servicio publica un archivo nacional (JSON comprimido con gzip) con el pronóstico de 4 días de
cada municipio. Se guarda en bronce solo el estado de Colima (ides = 6) para no llenar el repositorio.

Uso (desde la raíz):  python -m extractores.smn
"""
from __future__ import annotations

import argparse
import gzip
import json
import logging
import sys

from .base import ExtractorEtico, bitacora, guardar_bronce

URLS = [
    "https://smn.conagua.gob.mx/tools/GUI/webservices/index.php?method=1",
    "https://smn.conagua.gob.mx/webservices/index.php?method=1",
]
ESTADO = "6"            # Colima
log = logging.getLogger("extractores")


def decodificar(contenido: bytes):
    if contenido[:2] == b"\x1f\x8b":
        contenido = gzip.decompress(contenido)
    return json.loads(contenido.decode("utf-8-sig"))


def filtrar_colima(registros: list[dict]) -> list[dict]:
    return [r for r in registros if str(r.get("ides", "")).lstrip("0") == ESTADO]


def capturar(corrida: str = "") -> dict:
    ex = ExtractorEtico(pausa=2)
    with bitacora("smn_diario", corrida) as est:
        ultimo = None
        for url in URLS:
            try:
                r = ex.get(url, timeout=120)
                datos = decodificar(r.content)
                break
            except PermissionError:
                raise
            except Exception as e:  # noqa: BLE001 - se prueba la siguiente dirección documentada
                ultimo = e
                log.warning("SMN %s: %s", url, e)
        else:
            raise RuntimeError(f"El SMN no respondió en ninguna dirección: {ultimo}")
        colima = filtrar_colima(datos if isinstance(datos, list) else [])
        if not colima:
            raise ValueError("El SMN respondió sin municipios de Colima")
        fila = guardar_bronce("clima", "smn_diario", colima, url,
                              {"registros": len(colima), "modo": "smn", "filtro": "ides=6 (Colima)",
                               "registros_nacionales": len(datos)})
        est.update(registros=len(colima), nuevos=int(fila["resultado"] == "nuevo"))
    return fila


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--corrida", default="")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    capturar(a.corrida)
    return 0


if __name__ == "__main__":
    sys.exit(main())
