"""Extractor ético (base del Kit TDL) con bitácora de ejecuciones y escritura en la capa bronce.

* Lee robots.txt y su Crawl-delay; si prohíbe la ruta, se detiene (PermissionError).
* Se identifica con un User-Agent honesto y espera al menos 1.5 s entre peticiones al mismo dominio.
* Reintenta con espera exponencial ante 429 o 5xx.
* Guarda la respuesta cruda con metadatos de captura y su SHA-256; si no cambió, no duplica.
* Cada ejecución queda en calidad/bitacora_captura.csv (base para fiabilidad: MTBF, MTTR y disponibilidad).
* Los tokens van en encabezados o se ocultan; nunca se escriben en disco ni en la bitácora.
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import json
import logging
import os
import time
import urllib.robotparser
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlparse

import requests

REPO = Path(__file__).resolve().parents[1]
CONFIG = json.loads((REPO / "config" / "fuentes.json").read_text(encoding="utf-8"))
# El correo de contacto se toma de la variable TDL_CONTACTO (secret o variable de GitHub), no del código
UA = CONFIG["user_agent"].format(contacto=os.getenv("TDL_CONTACTO") or "ver README del repositorio")
BRONCE = REPO / "data" / "bronce"
MANIFIESTO = BRONCE / "_manifiesto.csv"
BITACORA = REPO / "calidad" / "bitacora_captura.csv"
CAMPOS_MANIFIESTO = ["timestamp_utc", "fuente", "clave", "url_sin_token", "sha256", "registros", "archivo",
                     "resultado"]
CAMPOS_BITACORA = ["inicio_utc", "fin_utc", "duracion_s", "fuente", "estado", "registros", "nuevos", "error",
                   "corrida"]

log = logging.getLogger("extractores")


def ahora() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def ocultar(texto: str, secreto: str | None) -> str:
    return texto.replace(secreto, "***") if secreto else texto


class ExtractorEtico:
    def __init__(self, pausa: float | None = None):
        self.pausa = max(1.0, pausa or CONFIG.get("pausa_seg", 1.5))   # el proyecto exige mínimo 1 s
        self.robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}
        self.ultimo: dict[str, float] = {}
        self.sesion = requests.Session()
        self.sesion.headers["User-Agent"] = UA

    def _reglas(self, url: str):
        p = urlparse(url)
        base = f"{p.scheme}://{p.netloc}"
        if base not in self.robots:
            rp = urllib.robotparser.RobotFileParser()
            try:
                r = self.sesion.get(base + "/robots.txt", timeout=20)
                if r.status_code == 404:
                    rp = None                      # sin robots.txt: no hay restricciones declaradas
                else:
                    r.raise_for_status()
                    rp.parse(r.text.splitlines())
            except requests.RequestException as e:
                log.warning("No se pudo leer robots.txt de %s (%s); API documentada, se continúa", base, e)
                rp = None
            self.robots[base] = rp
        return self.robots[base]

    def permitido(self, url: str) -> bool:
        reglas = self._reglas(url)
        return True if reglas is None else reglas.can_fetch(UA, url)

    def get(self, url: str, intentos: int = 3, timeout: int = 60, **kw) -> requests.Response:
        reglas = self._reglas(url)
        if reglas is not None and not reglas.can_fetch(UA, url):
            raise PermissionError(f"robots.txt no permite {urlparse(url).path}")
        dominio = urlparse(url).netloc
        pausa = max(self.pausa, (reglas.crawl_delay(UA) if reglas else None) or 0)
        ultimo_error = None
        for i in range(intentos):
            espera = pausa - (time.time() - self.ultimo.get(dominio, 0))
            if espera > 0:
                time.sleep(espera)
            try:
                r = self.sesion.get(url, timeout=timeout, **kw)
            except requests.RequestException as e:
                ultimo_error = e
                self.ultimo[dominio] = time.time()
                time.sleep(pausa * 2 ** i)
                continue
            self.ultimo[dominio] = time.time()
            if r.status_code == 429 or r.status_code >= 500:
                ultimo_error = RuntimeError(f"HTTP {r.status_code}")
                time.sleep(pausa * 2 ** i)              # espera exponencial ante saturación
                continue
            r.raise_for_status()
            return r
        raise RuntimeError(f"Sin respuesta válida de {dominio} tras {intentos} intentos: {ultimo_error}")


# ------------------------------------------------------------------ capa bronce y manifiesto
def _anexar(ruta: Path, campos: list[str], fila: dict) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    nuevo = not ruta.exists()
    with ruta.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=campos, extrasaction="ignore")
        if nuevo:
            w.writeheader()
        w.writerow(fila)


def ultimo_hash(fuente: str, clave: str) -> str | None:
    if not MANIFIESTO.exists():
        return None
    ultimo = None
    with MANIFIESTO.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["fuente"] == fuente and r["clave"] == clave and r["resultado"] == "nuevo":
                ultimo = r["sha256"]
    return ultimo


def guardar_bronce(fuente: str, clave: str, respuesta, url: str, metadatos: dict | None = None,
                   secreto: str | None = None) -> dict:
    """Guarda {'_captura': metadatos, 'respuesta': crudo} en data/bronce/<fuente>/<clave>/<fecha>.json."""
    t = ahora()
    huella = sha256(json.dumps(respuesta, sort_keys=True, ensure_ascii=False).encode("utf-8"))
    n = len(respuesta) if isinstance(respuesta, list) else int((metadatos or {}).get("registros", 1))
    fila = {"timestamp_utc": t.isoformat(timespec="seconds"), "fuente": fuente, "clave": clave,
            "url_sin_token": ocultar(url, secreto), "sha256": huella, "registros": n}
    if huella == ultimo_hash(fuente, clave):
        fila["resultado"] = "sin_cambios"
    else:
        destino = BRONCE / fuente / clave / f"{t:%Y-%m-%d_%H%M%S}.json"
        destino.parent.mkdir(parents=True, exist_ok=True)
        payload = {"_captura": {"fuente": fuente, "clave": clave, "capturado_utc": fila["timestamp_utc"],
                                "url_sin_token": fila["url_sin_token"], "user_agent": UA, "sha256": huella,
                                **(metadatos or {})},
                   "respuesta": respuesta}
        destino.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
        fila.update(archivo=str(destino.relative_to(REPO)), resultado="nuevo")
    _anexar(MANIFIESTO, CAMPOS_MANIFIESTO, fila)
    log.info("[%s/%s] %s (%s registros)", fuente, clave, fila["resultado"], n)
    return fila


@contextmanager
def bitacora(fuente: str, corrida: str = "", secreto: str | None = None):
    """Registra cada ejecución (éxito o falla) en calidad/bitacora_captura.csv."""
    inicio = ahora()
    estado = {"registros": 0, "nuevos": 0}
    error = ""
    try:
        yield estado
        resultado = "exito"
    except Exception as e:  # noqa: BLE001 - se registra y se vuelve a lanzar
        resultado, error = "falla", ocultar(f"{type(e).__name__}: {e}", secreto)[:300]
        raise
    finally:
        fin = ahora()
        _anexar(BITACORA, CAMPOS_BITACORA, {
            "inicio_utc": inicio.isoformat(timespec="seconds"), "fin_utc": fin.isoformat(timespec="seconds"),
            "duracion_s": round((fin - inicio).total_seconds(), 1), "fuente": fuente, "estado": resultado,
            "registros": estado["registros"], "nuevos": estado["nuevos"], "error": error, "corrida": corrida})
