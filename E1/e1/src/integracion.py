"""Lectura de Bronce e integración de fuentes heterogéneas (INEGI BIE y Banxico SIE).

Discrepancias que se resuelven aquí:
  * Esquema: INEGI entrega Series[0].OBSERVATIONS[{TIME_PERIOD, OBS_VALUE}];
             Banxico entrega bmx.series[0].datos[{fecha, dato}].
  * Formato de fecha: '2024/03' (INEGI, mensual) vs '15/03/2024' (Banxico, día/mes/año).
  * Tipo del valor: ambos llegan como texto; Banxico usa coma de miles ('1,234.56') y 'N/E'.
  * Frecuencia: Banxico es diaria y se agrega a mensual (promedio) -> reducción por agregación.
  * Revisiones: si la misma serie y periodo aparece en varias capturas con valores distintos
    (INEGI revisa cifras preliminares), gana la captura más reciente y el conflicto se registra.
  * Nombres: cada serie se mapea a (entidad, variable, unidad, fuente) con config.SERIES.

Linaje: cada registro lleva desde aquí
  * ruta_bronce   archivo crudo de origen (relativo a la carpeta Bronce)
  * sha256_bronce huella del archivo, para comprobar que no cambió después
  * id_bronce     ruta + periodo exacto (o rango de días si es un promedio mensual)
  * captura       fecha y hora UTC de ingesta (la escribe el extractor en el nombre del archivo)
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import config

COLUMNAS_LINAJE = ["captura", "archivo", "ruta_bronce", "sha256_bronce", "id_bronce"]


# ------------------------------------------------------------------ lectura de Bronce
def _fecha_captura(archivo: Path) -> pd.Timestamp:
    """El extractor nombra los archivos AAAA-MM-DD_hhmmss.json."""
    return pd.to_datetime(archivo.stem, format="%Y-%m-%d_%H%M%S", errors="coerce")


def _filas_inegi(payload: dict) -> list[tuple[str, object]]:
    obs = (payload.get("Series") or [{}])[0].get("OBSERVATIONS") or []
    return [(o.get("TIME_PERIOD"), o.get("OBS_VALUE")) for o in obs]


def _filas_banxico(payload: dict) -> list[tuple[str, object]]:
    datos = ((payload.get("bmx") or {}).get("series") or [{}])[0].get("datos") or []
    return [(d.get("fecha"), d.get("dato")) for d in datos]


LECTORES = {"inegi": _filas_inegi, "banxico": _filas_banxico}


def leer_bronce(dir_bronce: Path) -> pd.DataFrame:
    """Lee TODAS las capturas crudas de Bronce a un formato largo, todavía como texto.

    Optimización E3:
      * se acumulan listas por columna y se crea UN solo DataFrame al final (antes: un dict por
        registro, que ocupa mucha más memoria);
      * las columnas que se repiten por archivo se guardan como 'category';
      * un archivo corrupto (JSON inválido, vacío o con estructura inesperada) ya no detiene la
        corrida: se registra en df.attrs["archivos_invalidos"] con su motivo y se sigue con los demás.
    """
    col = {c: [] for c in ["serie", "fuente", "periodo_crudo", "valor_crudo", "captura", "archivo",
                           "ruta_bronce", "sha256_bronce"]}
    invalidos = []
    for fuente, lector in LECTORES.items():
        for archivo in sorted((dir_bronce / fuente).glob("*/*.json")):
            ruta = archivo.relative_to(dir_bronce).as_posix()
            try:
                crudo = archivo.read_bytes()
                payload = json.loads(crudo)
                if not isinstance(payload, dict):
                    raise ValueError("la raíz del JSON no es un objeto")
                filas = lector(payload)
            except (ValueError, UnicodeDecodeError, AttributeError, IndexError, TypeError) as e:
                invalidos.append({"ruta_bronce": ruta, "fuente": fuente, "serie": archivo.parent.name,
                                  "motivo": f"archivo Bronce ilegible: {type(e).__name__}: {e}"[:200]})
                continue
            if not filas:
                invalidos.append({"ruta_bronce": ruta, "fuente": fuente, "serie": archivo.parent.name,
                                  "motivo": "archivo Bronce sin observaciones"})
                continue
            n = len(filas)
            col["periodo_crudo"].extend(p for p, _ in filas)
            col["valor_crudo"].extend(None if v is None else str(v) for _, v in filas)
            for c, v in (("serie", archivo.parent.name), ("fuente", fuente), ("captura", _fecha_captura(archivo)),
                         ("archivo", archivo.name), ("ruta_bronce", ruta),
                         ("sha256_bronce", hashlib.sha256(crudo).hexdigest())):
                col[c].extend([v] * n)
    df = pd.DataFrame(col)
    for c in ["serie", "fuente", "archivo", "ruta_bronce", "sha256_bronce"]:
        df[c] = df[c].astype("category")
    df["id_bronce"] = df["ruta_bronce"].astype(str) + "#" + df["periodo_crudo"].astype(str)
    df = df[["serie", "fuente", "periodo_crudo", "valor_crudo", *COLUMNAS_LINAJE]]
    df.attrs["archivos_invalidos"] = invalidos
    return df


# ------------------------------------------------------------------ tipado
def es_faltante_declarado(valor_crudo: pd.Series) -> pd.Series:
    """True si la fuente declaró el dato como no disponible (None, '', 'N/E', ...)."""
    texto = valor_crudo.astype("string").str.strip()
    return (texto.isna() | texto.isin(config.FALTANTES_DECLARADOS)).fillna(True).astype(bool)


def parsear_fecha(periodo: pd.Series, fuente: pd.Series) -> pd.Series:
    """Convierte '2024/03' (INEGI) y '15/03/2024' (Banxico) a Timestamp; inválidas -> NaT."""
    texto = periodo.astype("string").str.strip()
    inegi = pd.to_datetime(texto.where(fuente == "inegi"), format="%Y/%m", errors="coerce")
    banxico = pd.to_datetime(texto.where(fuente == "banxico"), format="%d/%m/%Y", errors="coerce")
    return inegi.fillna(banxico)


def parsear_valor(valor_crudo: pd.Series) -> pd.Series:
    """Texto -> float. Quita comas de miles. Los faltantes declarados y el texto no numérico
    quedan como NaN; la Puerta de Calidad distingue ambos casos usando valor_crudo."""
    texto = valor_crudo.astype("string").str.strip().str.replace(",", "", regex=False)
    return pd.to_numeric(texto, errors="coerce").astype("float64")


def tipar(crudo: pd.DataFrame) -> pd.DataFrame:
    df = crudo.copy()
    df["fecha"] = parsear_fecha(df["periodo_crudo"], df["fuente"])
    df["valor"] = parsear_valor(df["valor_crudo"])
    meta = pd.DataFrame.from_dict(config.SERIES, orient="index")
    df = df.join(meta, on="serie")
    # Series en Bronce que no están en el catálogo conservan nulos y la Puerta las rechaza.
    return df


# ------------------------------------------------------------------ resolución de conflictos
def resolver_revisiones(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Para cada (serie, fecha) conserva la captura más reciente. Devuelve también la tabla
    de conflictos (mismo periodo con valores distintos entre capturas) para documentarlos.
    Optimización E3: el texto de conflictos se arma solo para las llaves en conflicto."""
    df = df.sort_values(["serie", "periodo_crudo", "captura"])
    llave = ["serie", "periodo_crudo"]
    n = df.groupby(llave, sort=False)["valor_crudo"].nunique()
    en_conflicto = n[n > 1].index
    if len(en_conflicto):
        sub = df.set_index(llave).loc[en_conflicto].reset_index()
        conflictos = (sub.groupby(llave, sort=True)
                      .agg(valores=("valor_crudo", lambda s: " -> ".join(map(str, s))),
                           capturas=("captura", "count"))
                      .reset_index())
    else:
        conflictos = pd.DataFrame(columns=[*llave, "valores", "capturas"])
    ultimo = df.drop_duplicates(subset=llave, keep="last")
    return ultimo, conflictos


# ------------------------------------------------------------------ reducción por agregación
def a_mensual(df: pd.DataFrame) -> pd.DataFrame:
    """Series diarias (Banxico) -> promedio mensual. Series mensuales se normalizan al día 1.
    Solo agrega registros con fecha y valor válidos; los inválidos pasan intactos para que
    la Puerta de Calidad los envíe a cuarentena con su motivo."""
    df = df.copy()
    df["mes"] = df["fecha"].dt.to_period("M").dt.to_timestamp()
    es_diaria = df["fuente"].eq("banxico")
    valido = df["fecha"].notna() & df["valor"].notna()

    diarias_ok = df[es_diaria & valido]
    agregadas = (diarias_ok.groupby(["serie", "fuente", "entidad", "variable", "unidad", "mes"],
                                    dropna=False)
                 .agg(valor=("valor", "mean"), n_dias=("valor", "size"),
                      captura=("captura", "max"), archivo=("archivo", "last"),
                      ruta_bronce=("ruta_bronce", "last"), sha256_bronce=("sha256_bronce", "last"),
                      primer_dia=("periodo_crudo", "first"), ultimo_dia=("periodo_crudo", "last"))
                 .reset_index())
    # Linaje de un promedio: el archivo y el rango de días que se promediaron
    agregadas["id_bronce"] = (agregadas["ruta_bronce"] + "#" + agregadas["primer_dia"].astype(str)
                              + ".." + agregadas["ultimo_dia"].astype(str))
    agregadas = agregadas.drop(columns=["primer_dia", "ultimo_dia"])
    agregadas["valor_crudo"] = agregadas["valor"].round(6).astype(str)
    agregadas["origen"] = "promedio_mensual_de_" + agregadas["n_dias"].astype(str) + "_dias"

    # Un día no numérico de Banxico no se promedia: se manda a la Puerta para quedar registrado.
    # Los días con faltante declarado ('N/E') simplemente no entran al promedio.
    diarias_malas = df[es_diaria & ~valido & ~es_faltante_declarado(df["valor_crudo"])].copy()
    diarias_malas["origen"] = "dato_diario_invalido"
    diarias_malas["mes"] = diarias_malas["fecha"]   # conserva el día exacto para rastrearlo

    mensuales = df[~es_diaria].copy()
    mensuales["origen"] = "dato_mensual"
    mensuales["mes"] = mensuales["mes"].where(mensuales["fecha"].notna())

    salida = pd.concat([mensuales, diarias_malas, agregadas], ignore_index=True)
    salida["fecha"] = salida["mes"]
    return salida.drop(columns=["mes", "n_dias", "periodo_crudo"], errors="ignore")


def completar_calendario(df: pd.DataFrame) -> pd.DataFrame:
    """Hace explícitos los meses ausentes dentro del rango de cada serie (faltantes implícitos),
    para que el diagnóstico de faltantes los vea."""
    piezas = []
    for serie, g in df[df["fecha"].notna()].groupby("serie"):
        meses = pd.date_range(g["fecha"].min(), g["fecha"].max(), freq="MS")
        faltan = meses.difference(pd.DatetimeIndex(g["fecha"]))
        if len(faltan):
            base = g.iloc[0]
            piezas.append(pd.DataFrame({
                "serie": serie, "fuente": base["fuente"], "entidad": base["entidad"],
                "variable": base["variable"], "unidad": base["unidad"], "fecha": faltan,
                "valor_crudo": None, "valor": np.nan, "captura": pd.NaT,
                "archivo": "", "ruta_bronce": "", "sha256_bronce": "", "id_bronce": "",
                "origen": "mes_ausente_en_fuente"}))
    return pd.concat([df, *piezas], ignore_index=True) if piezas else df


def integrar(dir_bronce: Path) -> tuple[pd.DataFrame, dict]:
    """Bronce -> tabla larga unificada, lista para la Puerta de Calidad."""
    crudo = leer_bronce(dir_bronce)
    if crudo.empty and not crudo.attrs.get("archivos_invalidos"):
        raise FileNotFoundError(f"No hay capturas en {dir_bronce}. Corre primero el extractor de E0 "
                                "o usa --demo.")
    tipado = tipar(crudo)
    for c in ["serie", "fuente", "archivo", "ruta_bronce", "sha256_bronce"]:
        tipado[c] = tipado[c].astype(str)   # de vuelta a texto para la Puerta de Calidad
    unico, conflictos = resolver_revisiones(tipado)
    mensual = completar_calendario(a_mensual(unico))
    mensual = mensual.sort_values(["serie", "fecha"]).reset_index(drop=True)
    resumen = {
        "registros_bronce": int(len(crudo)),
        "capturas_leidas": int(crudo[["serie", "archivo"]].drop_duplicates().shape[0]),
        "series": sorted(crudo["serie"].unique().tolist()),
        "conflictos_de_revision": int(len(conflictos)),
        "archivos_bronce_invalidos": len(crudo.attrs.get("archivos_invalidos", [])),
        "registros_integrados": int(len(mensual)),
    }
    return mensual, {"resumen": resumen, "conflictos": conflictos,
                     "archivos_invalidos": pd.DataFrame(crudo.attrs.get("archivos_invalidos", []))}
