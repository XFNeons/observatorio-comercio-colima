"""Bronce → Puerta de Calidad → Plata → Oro para la peluquería.

Bronce  data/bronce/citas/*.csv        exportaciones tal como salen del sistema de citas o de Excel
Plata   data/plata/citas.csv           una fila por cita válida, normalizada y con su linaje
Oro     data/oro/*.csv                 tablas diarias, mensuales, por servicio, estilista y hora,
                                       ingresos reales (INPC de Banxico) y competencia (DENUE)

Uso:  python -m peluqueria.src.pipeline
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import logging
import unicodedata

import numpy as np
import pandas as pd

from . import calidad, competencia, config

log = logging.getLogger("peluqueria")
N = config.NEGOCIO


# ------------------------------------------------------------------ Bronce
def _sha256(ruta) -> str:
    return hashlib.sha256(ruta.read_bytes()).hexdigest()


def manifiesto() -> pd.DataFrame:
    """Registro de ingesta: la primera vez que el pipeline ve cada archivo (por su huella)."""
    ruta = config.BRONCE_CITAS.parent / "manifiesto_citas.csv"
    previo = pd.read_csv(ruta, dtype=str) if ruta.exists() else pd.DataFrame(
        columns=["archivo", "sha256", "filas", "primera_ingesta_utc"])
    ahora = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    nuevos = []
    for f in sorted(config.BRONCE_CITAS.glob("*.csv")):
        h = _sha256(f)
        if not ((previo["archivo"] == f.name) & (previo["sha256"] == h)).any():
            filas = sum(1 for _ in f.open(encoding="utf-8-sig")) - 1
            nuevos.append({"archivo": f.name, "sha256": h, "filas": str(filas), "primera_ingesta_utc": ahora})
    m = pd.concat([previo, pd.DataFrame(nuevos)], ignore_index=True) if nuevos else previo
    m.to_csv(ruta, index=False)
    return m


def leer_bronce() -> pd.DataFrame:
    m = manifiesto()
    partes = []
    for f in sorted(config.BRONCE_CITAS.glob("*.csv")):
        h = _sha256(f)
        ingesta = m.loc[(m["archivo"] == f.name) & (m["sha256"] == h), "primera_ingesta_utc"].iloc[0]
        d = pd.read_csv(f, dtype=str, keep_default_na=False, encoding="utf-8-sig")
        d.columns = [c.strip().lower() for c in d.columns]
        faltan = [c for c in config.COLUMNAS_PLANTILLA if c not in d.columns]
        if faltan:
            raise calidad.PuertaCerrada(f"{f.name}: faltan columnas {faltan} (ver plantilla/citas_plantilla.csv)")
        d = d[config.COLUMNAS_PLANTILLA].assign(archivo_bronce=f.name, fila_bronce=np.arange(2, len(d) + 2),
                                                sha256_bronce=h, fecha_ingesta=ingesta)
        partes.append(d)
    if not partes:
        raise FileNotFoundError(f"No hay exportaciones en {config.BRONCE_CITAS}")
    return pd.concat(partes, ignore_index=True)


# ------------------------------------------------------------------ normalización (antes de la Puerta)
def _sin_acentos(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn").lower()


def _catalogo(valores: list[str]):
    mapa = {_sin_acentos(v): v for v in valores}
    return lambda s: s.map(lambda x: mapa.get(_sin_acentos(" ".join(str(x).split())), " ".join(str(x).split())))


def _numero(s: pd.Series) -> pd.Series:
    limpio = s.str.replace(r"[$\s]", "", regex=True).str.replace(",", "", regex=False)
    return pd.to_numeric(limpio.replace("", np.nan), errors="coerce")


def _fecha(s: pd.Series) -> pd.Series:
    iso = pd.to_datetime(s.where(s.str.match(r"^\d{4}-\d{2}-\d{2}$")), format="%Y-%m-%d", errors="coerce")
    dmy = pd.to_datetime(s.where(s.str.match(r"^\d{1,2}/\d{1,2}/\d{4}$")), format="%d/%m/%Y", errors="coerce")
    return iso.fillna(dmy)


def _hora(s: pd.Series) -> pd.Series:
    partes = s.str.extract(r"^\s*(\d{1,2}):(\d{2})")
    return pd.to_numeric(partes[0], errors="coerce") * 60 + pd.to_numeric(partes[1], errors="coerce")


def normalizar(b: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Limpieza determinista y documentada; no decide qué es válido (eso lo hace la Puerta)."""
    b = b.copy()
    for c in config.COLUMNAS_PLANTILLA:
        b[c] = b[c].astype(str).str.strip()
    b = b.sort_values(["archivo_bronce", "fila_bronce"])
    norm_serv = _catalogo(list(N["servicios"]))
    vacio = lambda s: s.replace("", None)
    out = pd.DataFrame({
        "id_cita": b["id_cita"],
        "fecha": _fecha(b["fecha"]),
        "hora_min": _hora(b["hora_inicio"]).astype(float),
        "servicio": norm_serv(b["servicio"]),
        "estilista": _catalogo(N["personal"])(b["estilista"]),
        "cliente_id": vacio(b["cliente_id"]),
        "canal": _catalogo(N["canales"])(b["canal"]),
        "estado": _catalogo(N["estados"])(b["estado"]),
        "precio": _numero(b["precio"]),
        "propina": _numero(b["propina"]).fillna(0.0),
        "metodo_pago": vacio(_catalogo(N["metodos_pago"])(b["metodo_pago"])),
        "fecha_cruda": b["fecha"], "hora_cruda": b["hora_inicio"], "precio_crudo": b["precio"],
        "servicio_crudo": b["servicio"],
        "archivo_bronce": b["archivo_bronce"], "fila_bronce": b["fila_bronce"].astype(float),
        "sha256_bronce": b["sha256_bronce"], "fecha_ingesta": b["fecha_ingesta"],
    })
    corregidos = {
        "precio_con_formato": int((b["precio"] != out["precio"].map(lambda v: "" if pd.isna(v) else f"{v:.0f}")).sum()),
        "servicio_normalizado": int((out["servicio"] != b["servicio"]).sum()),
        "fecha_dd_mm_aaaa": int(b["fecha"].str.contains("/").sum()),
    }
    # La misma cita exportada dos veces (traslape de exportaciones, aunque una venga con otro formato
    # de fecha o de precio): se compara ya normalizada y se queda la versión del archivo más reciente.
    llave = ["id_cita", "fecha", "hora_min", "servicio", "estilista", "cliente_id", "canal", "estado", "precio",
             "propina", "metodo_pago"]
    antes = len(out)
    out = out[~out[llave].astype(str).duplicated(keep="last")]
    duplicados_exactos = antes - len(out)
    return out.reset_index(drop=True), {"duplicados_exactos_eliminados": int(duplicados_exactos),
                                        "correcciones_de_formato": corregidos}


# ------------------------------------------------------------------ Plata
def a_plata(v: pd.DataFrame) -> pd.DataFrame:
    s = N["servicios"]
    p = v.assign(
        hora_inicio=v["hora_min"].map(lambda m: f"{int(m) // 60:02d}:{int(m) % 60:02d}"),
        categoria=v["servicio"].map(lambda x: s[x]["categoria"]),
        duracion_min=v["servicio"].map(lambda x: s[x]["duracion_min"]).astype(int),
        id_bronce=v["archivo_bronce"] + "#fila" + v["fila_bronce"].astype(int).astype(str),
    )
    cols = ["id_cita", "fecha", "hora_inicio", "hora_min", "servicio", "categoria", "duracion_min", "estilista",
            "cliente_id", "canal", "estado", "precio", "propina", "metodo_pago", "id_bronce", "archivo_bronce",
            "fila_bronce", "sha256_bronce", "fecha_ingesta"]
    return p[cols].sort_values(["fecha", "hora_min", "id_cita"]).reset_index(drop=True)


# ------------------------------------------------------------------ INPC (Banxico, capa pública)
def leer_inpc() -> pd.Series:
    archivos = sorted(config.BRONCE_INPC.glob("*.json")) if config.BRONCE_INPC.exists() else []
    if not archivos:
        return pd.Series(dtype=float)
    datos = json.loads(archivos[-1].read_text(encoding="utf-8"))["bmx"]["series"][0]["datos"]
    s = pd.Series({pd.to_datetime(d["fecha"], format="%d/%m/%Y"): float(d["dato"]) for d in datos
                   if d.get("dato") not in (None, "N/E")})
    return s.sort_index()


# ------------------------------------------------------------------ Oro
def _quincena(f: pd.Series) -> pd.Series:
    d, fin = f.dt.day, f.dt.days_in_month
    return d.isin([1, 2, 14, 15, 16]) | (d >= fin - 1)


def oro_diario(p: pd.DataFrame, desde=None, hasta=None) -> pd.DataFrame:
    at = p[p["estado"] == "atendida"]
    fechas = pd.date_range(desde or p["fecha"].min(), hasta or p["fecha"].max(), freq="D")
    g = pd.DataFrame(index=fechas)
    g["citas_atendidas"] = at.groupby("fecha").size()
    g["citas_canceladas"] = p[p["estado"] == "cancelada"].groupby("fecha").size()
    g["no_show"] = p[p["estado"] == "no_show"].groupby("fecha").size()
    g["ingresos"] = at.groupby("fecha")["precio"].sum()
    g["propinas"] = at.groupby("fecha")["propina"].sum()
    g["minutos_atendidos"] = at.groupby("fecha")["duracion_min"].sum()
    g = g.fillna(0)
    g.index.name = "fecha"
    g = g.reset_index()
    g["dia_semana"] = g["fecha"].dt.dayofweek
    g["minutos_disponibles"] = g["dia_semana"].map(config.minutos_abiertos) * N["sillas"]
    g["abierto"] = (g["minutos_disponibles"] > 0) & (g["citas_atendidas"] + g["citas_canceladas"] + g["no_show"] > 0)
    g["ocupacion_pct"] = np.where(g["minutos_disponibles"] > 0,
                                  100 * g["minutos_atendidos"] / g["minutos_disponibles"].replace(0, np.nan), np.nan)
    g["ticket_promedio"] = g["ingresos"] / g["citas_atendidas"].replace(0, np.nan)
    g["quincena"] = _quincena(g["fecha"])
    for c in ("citas_atendidas", "citas_canceladas", "no_show"):
        g[c] = g[c].astype(int)
    return g


def oro_mensual(p: pd.DataFrame, d: pd.DataFrame, inpc: pd.Series) -> pd.DataFrame:
    at = p[p["estado"] == "atendida"].assign(mes=lambda x: x["fecha"].dt.to_period("M").dt.to_timestamp())
    todas = p.assign(mes=p["fecha"].dt.to_period("M").dt.to_timestamp())
    dd = d.assign(mes=d["fecha"].dt.to_period("M").dt.to_timestamp())
    m = pd.DataFrame({
        "citas_atendidas": at.groupby("mes").size(),
        "ingresos": at.groupby("mes")["precio"].sum(),
        "propinas": at.groupby("mes")["propina"].sum(),
        "clientes_identificados": at.dropna(subset=["cliente_id"]).groupby("mes")["cliente_id"].nunique(),
        "no_show_pct": 100 * todas.groupby("mes")["estado"].apply(lambda s: (s == "no_show").mean()),
        "cancelacion_pct": 100 * todas.groupby("mes")["estado"].apply(lambda s: (s == "cancelada").mean()),
        "dias_abiertos": dd[dd["abierto"]].groupby("mes").size(),
        "ocupacion_pct": dd[dd["minutos_disponibles"] > 0].groupby("mes")
        .apply(lambda x: 100 * x["minutos_atendidos"].sum() / x["minutos_disponibles"].sum()),
    })
    primera = at.dropna(subset=["cliente_id"]).groupby("cliente_id")["mes"].min()
    m["clientes_nuevos"] = primera.value_counts()
    m = m.fillna({"clientes_nuevos": 0})
    m["ticket_promedio"] = m["ingresos"] / m["citas_atendidas"]
    m["citas_por_dia"] = m["citas_atendidas"] / m["dias_abiertos"]
    if len(inpc):
        base = inpc.iloc[-1]
        f = inpc.reindex(m.index)
        m["inpc"] = f
        m["ingresos_reales"] = m["ingresos"] * base / f
        m["ticket_real"] = m["ticket_promedio"] * base / f
    def _ultimo_dia_abierto(mes):
        dias = pd.date_range(mes, mes + pd.offsets.MonthEnd(0), freq="D")
        abiertos = [f for f in dias if config.horario(f.dayofweek) is not None]
        return abiertos[-1] if abiertos else dias[-1]
    m["mes_completo"] = m.index.map(lambda x: _ultimo_dia_abierto(x) <= p["fecha"].max())
    m.index.name = "mes"
    return m.round(3).reset_index()


def oro_dimension(p: pd.DataFrame, col: str) -> pd.DataFrame:
    at = p[p["estado"] == "atendida"].assign(mes=lambda x: x["fecha"].dt.to_period("M").dt.to_timestamp())
    return (at.groupby(["mes", col]).agg(citas=("id_cita", "size"), ingresos=("precio", "sum"),
                                         minutos=("duracion_min", "sum"))
            .reset_index())


def oro_dia_hora(p: pd.DataFrame, d: pd.DataFrame, meses: int = 12) -> pd.DataFrame:
    """Citas promedio y sillas ocupadas por día de la semana y hora, últimos 12 meses."""
    fin = p["fecha"].max()
    ini = fin - pd.DateOffset(months=meses)
    at = p[(p["estado"] == "atendida") & (p["fecha"] > ini)].copy()
    dias = d[(d["fecha"] > ini) & d["abierto"]].groupby("dia_semana").size()
    filas = []
    for _, r in at.iterrows():                       # reparte la duración de cada cita en las horas que ocupa
        t, fin_c = r["hora_min"], r["hora_min"] + r["duracion_min"]
        while t < fin_c:
            h = int(t // 60)
            corte = min(fin_c, (h + 1) * 60)
            filas.append((r["fecha"].dayofweek, h, (corte - t) / 60, 1 if t == r["hora_min"] else 0))
            t = corte
    x = pd.DataFrame(filas, columns=["dia_semana", "hora", "sillas_hora", "inicios"])
    g = x.groupby(["dia_semana", "hora"]).sum().reset_index()
    g["dias_observados"] = g["dia_semana"].map(dias)
    g["citas_que_inician"] = g["inicios"] / g["dias_observados"]
    g["sillas_ocupadas_prom"] = g["sillas_hora"] / g["dias_observados"]
    g["ocupacion_pct"] = 100 * g["sillas_ocupadas_prom"] / N["sillas"]
    g["dia"] = g["dia_semana"].map(lambda i: config.DIAS_ES[i])
    return g[["dia_semana", "dia", "hora", "citas_que_inician", "sillas_ocupadas_prom", "ocupacion_pct"]].round(3)


def oro_clientes(p: pd.DataFrame) -> pd.DataFrame:
    """Recurrencia agregada (sin identificadores): visitas por cliente y días entre visitas."""
    at = p[(p["estado"] == "atendida") & p["cliente_id"].notna()].sort_values("fecha")
    gap = at.groupby("cliente_id")["fecha"].diff().dt.days
    vis = at.groupby("cliente_id").size()
    return pd.DataFrame([{
        "clientes_identificados": int(vis.size),
        "visitas_por_cliente_prom": round(float(vis.mean()), 2),
        "pct_clientes_que_regresan": round(100 * float((vis > 1).mean()), 1),
        "dias_entre_visitas_mediana": float(gap.median()),
        "pct_citas_sin_cliente_id": round(100 * float(p.loc[p["estado"] == "atendida", "cliente_id"].isna().mean()), 1),
    }])


def correr(hoy: pd.Timestamp | None = None) -> dict:
    config.asegurar_carpetas()
    b = leer_bronce()
    norm, info = normalizar(b)
    validos, cuarentena, resumen = calidad.aplicar_puerta(norm, escribir=True, hoy=hoy)
    p = a_plata(validos)
    p.to_csv(config.PLATA / "citas.csv", index=False)

    inpc = leer_inpc()
    d = oro_diario(p)
    m = oro_mensual(p, d, inpc)
    d.to_csv(config.ORO / "diario.csv", index=False)
    m.to_csv(config.ORO / "mensual.csv", index=False)
    oro_dimension(p, "servicio").to_csv(config.ORO / "servicios_mensual.csv", index=False)
    oro_dimension(p, "estilista").to_csv(config.ORO / "estilistas_mensual.csv", index=False)
    oro_dimension(p, "canal").to_csv(config.ORO / "canales_mensual.csv", index=False)
    oro_dia_hora(p, d).to_csv(config.ORO / "dia_hora.csv", index=False)
    oro_clientes(p).to_csv(config.ORO / "clientes.csv", index=False)
    comp = competencia.correr()

    reporte = {
        "generado_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "negocio": N["nombre"],
        "datos_de_ejemplo": any(f.name.startswith("ejemplo_") for f in config.BRONCE_CITAS.glob("*.csv")),
        "bronce": {"archivos": int(b["archivo_bronce"].nunique()), "filas": int(len(b))},
        "integracion": info,
        "puerta_de_calidad": resumen,
        "plata": {"citas": int(len(p)), "desde": str(p["fecha"].min().date()), "hasta": str(p["fecha"].max().date())},
        "oro": {"dias": int(len(d)), "meses": int(len(m)),
                "pesos_reales_de": str(inpc.index[-1].date()) if len(inpc) else None},
        "competencia": comp,
    }
    (config.REPORTES / "reporte_pipeline.json").write_text(json.dumps(reporte, ensure_ascii=False, indent=2, default=str),
                                                          encoding="utf-8")
    return reporte


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    print(json.dumps(correr(), ensure_ascii=False, indent=2, default=str))
