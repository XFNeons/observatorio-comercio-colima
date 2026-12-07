"""Lectura de la capa Bronce de citas: CSV o Excel, con los nombres de columna que traiga el negocio.

El dueño no tiene que adaptar su archivo a la plantilla:
  * acepta .csv y .xlsx (todas las hojas con encabezados reconocibles);
  * reconoce sinónimos comunes de cada columna (Folio, Total, Importe, Forma de pago, Barbero…)
    y respeta el mapeo explícito de negocio.json → "mapeo_columnas";
  * las columnas opcionales que falten se llenan con los valores de "valores_por_defecto";
  * si la columna de cliente trae nombres en lugar de códigos, se reemplazan por un código
    seudónimo antes de salir de esta función (y se avisa para quitarlos del archivo).
"""
from __future__ import annotations

import hashlib
import logging
import os
import re
import secrets
import unicodedata

import numpy as np
import pandas as pd

from . import config

log = logging.getLogger("peluqueria")
EXTENSIONES = (".csv", ".xlsx")
OBLIGATORIAS = ["fecha", "hora_inicio", "servicio", "precio"]
HOJAS_AUXILIARES = {"instrucciones", "catalogos"}      # hojas de la plantilla de Excel que no son citas

SINONIMOS = {
    "id_cita": ["id_cita", "id cita", "id", "folio", "no", "num", "numero", "no cita", "numero de cita", "ticket"],
    "fecha": ["fecha", "dia", "date", "fecha cita", "fecha de la cita"],
    "hora_inicio": ["hora_inicio", "hora inicio", "hora de inicio", "hora", "horario", "inicio", "hora cita"],
    "servicio": ["servicio", "servicios", "concepto", "descripcion", "tratamiento", "trabajo"],
    "estilista": ["estilista", "empleado", "empleada", "barbero", "atendio", "atendido por", "colaborador", "personal"],
    "cliente_id": ["cliente_id", "id cliente", "codigo cliente", "cliente", "clienta"],
    "canal": ["canal", "origen", "medio", "como agendo", "agendo por"],
    "estado": ["estado", "estatus", "status", "situacion"],
    "precio": ["precio", "total", "monto", "importe", "cobro", "cobrado", "costo", "pago total"],
    "propina": ["propina", "propinas"],
    "metodo_pago": ["metodo_pago", "metodo de pago", "forma de pago", "tipo de pago", "pago", "forma pago"],
}


def _clave(t: str) -> str:
    t = "".join(c for c in unicodedata.normalize("NFD", str(t)) if unicodedata.category(c) != "Mn")
    return " ".join(re.sub(r"[^a-z0-9]+", " ", t.lower()).split())


def archivos() -> list:
    return sorted(f for f in config.BRONCE_CITAS.iterdir()
                  if f.suffix.lower() in EXTENSIONES and not f.name.startswith(("~$", ".")))


def _leer_crudo(f) -> list[pd.DataFrame]:
    if f.suffix.lower() == ".csv":
        return [pd.read_csv(f, dtype=str, keep_default_na=False, encoding="utf-8-sig")]
    hojas = pd.read_excel(f, sheet_name=None, dtype=str, keep_default_na=False)
    return [h.assign(_hoja=n) for n, h in hojas.items() if len(h)]


def mapear_columnas(d: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Devuelve el DataFrame con las columnas de la plantilla y el mapeo usado (columna original → plantilla)."""
    explicito = {_clave(k): v for k, v in config.NEGOCIO.get("mapeo_columnas", {}).items()}
    usadas, mapeo = set(), {}
    for col in d.columns:
        k = _clave(col)
        destino = explicito.get(k) or next((p for p, s in SINONIMOS.items() if k in {_clave(x) for x in s}), None)
        if destino and destino not in usadas:
            mapeo[col] = destino
            usadas.add(destino)
    faltan = [c for c in OBLIGATORIAS if c not in usadas]
    if faltan:
        raise ValueError(f"faltan columnas obligatorias {faltan}; columnas encontradas: {list(d.columns)}. "
                         "Agrega su nombre en negocio.json → mapeo_columnas")
    out = d.rename(columns=mapeo)[list(usadas)].copy()
    defecto = config.NEGOCIO.get("valores_por_defecto", {})
    for c in config.COLUMNAS_PLANTILLA:
        if c not in out:
            out[c] = defecto.get(c, "")
        elif c in defecto and c not in ("id_cita", "cliente_id"):
            out[c] = out[c].where(out[c].astype(str).str.strip() != "", defecto[c])
    return out[config.COLUMNAS_PLANTILLA], mapeo


def _sal() -> str:
    sal = os.getenv("PELUQUERIA_SAL")
    if not sal:
        sal = secrets.token_hex(16)
        log.warning("PELUQUERIA_SAL no está definida: los códigos de cliente seudónimos cambiarán en cada corrida")
    return sal


def seudonimizar(clientes: pd.Series) -> tuple[pd.Series, int]:
    """Códigos tipo C-0001 se respetan; cualquier otro texto (p. ej. un nombre) se vuelve C-<hash>."""
    s = clientes.fillna("").astype(str).str.strip()
    es_nombre = s.ne("") & ~s.str.match(r"^[A-Za-z]{0,3}-?\d+$")
    if es_nombre.any():
        sal = _sal()
        s = s.where(~es_nombre, s[es_nombre].map(
            lambda v: "C-" + hashlib.sha256((sal + _clave(v)).encode()).hexdigest()[:8]))
    return s, int(es_nombre.sum())


def leer_bronce(manifiesto: pd.DataFrame, sha256) -> tuple[pd.DataFrame, dict]:
    partes, info = [], {"archivos": {}, "clientes_seudonimizados": 0}
    for f in archivos():
        h = sha256(f)
        ingesta = manifiesto.loc[(manifiesto["archivo"] == f.name) & (manifiesto["sha256"] == h),
                                 "primera_ingesta_utc"].iloc[0]
        for crudo in _leer_crudo(f):
            hoja = crudo.pop("_hoja").iloc[0] if "_hoja" in crudo else None
            if hoja is not None and _clave(hoja) in HOJAS_AUXILIARES:
                continue
            crudo.columns = [str(c).strip() for c in crudo.columns]
            crudo = crudo[~crudo.apply(lambda r: all(str(v).strip() == "" for v in r), axis=1)]
            if crudo.empty:
                continue
            try:
                d, mapeo = mapear_columnas(crudo)
            except ValueError as e:
                if hoja is not None:            # una hoja auxiliar de Excel (precios, notas) no detiene la lectura
                    log.warning("%s, hoja %s: se omite (%s)", f.name, hoja, e)
                    continue
                raise ValueError(f"{f.name}: {e}") from e
            nombre = f.name if hoja is None else f"{f.name}[{hoja}]"
            d["cliente_id"], n = seudonimizar(d["cliente_id"])
            info["clientes_seudonimizados"] += n
            vacios = d["id_cita"].astype(str).str.strip().eq("")
            filas = np.asarray(crudo.index) + 2
            d.loc[vacios, "id_cita"] = [f"{nombre}#{i}" for i in filas[vacios.to_numpy()]]
            d = d.assign(archivo_bronce=nombre, fila_bronce=filas, sha256_bronce=h, fecha_ingesta=ingesta)
            info["archivos"][nombre] = {c: m for c, m in mapeo.items() if c != m}
            partes.append(d)
    if not partes:
        raise FileNotFoundError(f"No hay exportaciones (.csv o .xlsx) en {config.BRONCE_CITAS}")
    if info["clientes_seudonimizados"]:
        log.warning("%d citas traían el cliente con nombre: se reemplazó por un código. Quita los nombres del "
                    "archivo original antes de subirlo al repositorio.", info["clientes_seudonimizados"])
    return pd.concat(partes, ignore_index=True), info
