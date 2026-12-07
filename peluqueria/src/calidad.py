"""Puerta de Calidad (Pandera) para las citas de la peluquería, con cuarentena.

Misma regla que el observatorio: ninguna cita se borra en silencio. Cada fila que falla una
regla va a data/cuarentena/cuarentena_citas.csv (solo anexado) con el motivo, la regla, la
columna, el valor que falló, su archivo Bronce y la corrida. Solo lo válido llega a Plata.
"""
from __future__ import annotations

import datetime as dt

import pandas as pd

try:                                   # pandera >= 0.24
    import pandera.pandas as pa
except ImportError:                    # pandera < 0.24
    import pandera as pa
from pandera.errors import SchemaErrors

from . import config


class PuertaCerrada(RuntimeError):
    """Falla de esquema (faltan columnas): el lote completo no puede pasar a Plata."""


N = config.NEGOCIO
SERVICIOS = N["servicios"]
_NR = [config.NO_REGISTRADO]


def _dentro_de_horario(df: pd.DataFrame) -> pd.Series:
    """El negocio abre ese día y la cita empieza dentro del horario (hasta 15 min antes del cierre)."""
    dia = df["fecha"].dt.dayofweek
    ab = dia.map(lambda d: (config.horario(int(d)) or (None, None))[0] if pd.notna(d) else None)
    ci = dia.map(lambda d: (config.horario(int(d)) or (None, None))[1] if pd.notna(d) else None)
    ok = ab.notna() & (df["hora_min"] >= ab.fillna(1e9)) & (df["hora_min"] <= ci.fillna(-1e9) - 15)
    return ok | df["fecha"].isna() | df["hora_min"].isna()


def _precio_plausible(df: pd.DataFrame) -> pd.Series:
    """Atendida: precio entre 0.4× y 2.5× el de catálogo. Cancelada o no_show: no más que el catálogo."""
    lo, hi = N["precio_tolerancia"]
    cat = df["servicio"].map(lambda s: SERVICIOS.get(s, {}).get("precio"))
    atendida = df["estado"].eq("atendida")
    ok_at = df["precio"].between(cat * lo, cat * hi)
    ok_no = df["precio"].between(0, cat)
    return cat.isna() | df["precio"].isna() | (atendida & ok_at) | (~atendida & ok_no)


def _pago_si_atendida(df: pd.DataFrame) -> pd.Series:
    return ~df["estado"].eq("atendida") | df["metodo_pago"].notna()


def _propina_razonable(df: pd.DataFrame) -> pd.Series:
    return df["propina"].isna() | (df["propina"] <= df["precio"].fillna(0).clip(lower=0) + 1e-9)


def _linaje_completo(df: pd.DataFrame) -> pd.Series:
    return df["archivo_bronce"].fillna("").str.len().gt(0) & df["sha256_bronce"].fillna("").str.len().eq(64)


def _no_negativo(s: pd.Series) -> pd.Series:
    return s >= 0


MOTIVOS = {
    "dentro_de_horario": "La cita cae en un día cerrado o fuera del horario del negocio",
    "precio_plausible": "Precio fuera del rango plausible para el servicio (¿error de captura?)",
    "pago_si_atendida": "Cita atendida sin método de pago",
    "propina_razonable": "La propina es mayor que el precio del servicio",
    "linaje_completo": "La cita no tiene archivo Bronce de origen o su huella SHA-256",
    "no_negativo": "Monto negativo",
    "multiple_fields_uniqueness": "id_cita repetido con datos distintos en dos exportaciones",
    "field_uniqueness": "id_cita repetido con datos distintos en dos exportaciones",
    "not_nullable": "Campo obligatorio vacío o con formato inválido (fecha, hora o precio)",
    "isin": "Valor fuera del catálogo del negocio (servicio, estilista, canal, estado o pago)",
    "in_range": "Fecha u hora fuera del rango permitido",
}


def construir_esquema(hoy: pd.Timestamp | None = None) -> pa.DataFrameSchema:
    hoy = hoy or pd.Timestamp.today().normalize()
    cols = {
        "id_cita": pa.Column(str, nullable=False),
        "fecha": pa.Column("datetime64[ns]", pa.Check.in_range(pd.Timestamp(config.FECHA_MIN), hoy), nullable=False),
        "hora_min": pa.Column(float, pa.Check.in_range(0, 24 * 60 - 1), nullable=False),
        "servicio": pa.Column(str, pa.Check.isin(list(SERVICIOS)), nullable=False),
        "estilista": pa.Column(str, pa.Check.isin(N["personal"] + _NR), nullable=False),
        "cliente_id": pa.Column(str, nullable=True),
        "canal": pa.Column(str, pa.Check.isin(N["canales"] + _NR), nullable=False),
        "estado": pa.Column(str, pa.Check.isin(N["estados"]), nullable=False),
        "precio": pa.Column(float, pa.Check(_no_negativo, name="no_negativo"), nullable=False),
        "propina": pa.Column(float, pa.Check(_no_negativo, name="no_negativo"), nullable=True),
        "metodo_pago": pa.Column(str, pa.Check.isin(N["metodos_pago"] + _NR), nullable=True),
        "fecha_cruda": pa.Column(str, nullable=True),
        "hora_cruda": pa.Column(str, nullable=True),
        "precio_crudo": pa.Column(str, nullable=True),
        "servicio_crudo": pa.Column(str, nullable=True),
        "archivo_bronce": pa.Column(str, nullable=False),
        "fila_bronce": pa.Column(float, nullable=False),
        "sha256_bronce": pa.Column(str, nullable=False),
        "fecha_ingesta": pa.Column(str, nullable=False),
    }
    return pa.DataFrameSchema(
        columns=cols,
        checks=[pa.Check(_dentro_de_horario, name="dentro_de_horario"),
                pa.Check(_precio_plausible, name="precio_plausible"),
                pa.Check(_pago_si_atendida, name="pago_si_atendida"),
                pa.Check(_propina_razonable, name="propina_razonable"),
                pa.Check(_linaje_completo, name="linaje_completo")],
        unique=["id_cita"],
        strict=True,
        coerce=True,
        name="puerta_citas",
    )


def _motivo(check) -> str:
    base = str(check).split("(")[0]
    return MOTIVOS.get(base, str(check))


def aplicar_puerta(df: pd.DataFrame, escribir: bool = True,
                   hoy: pd.Timestamp | None = None) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    esquema = construir_esquema(hoy)
    corrida = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    df = df.reset_index(drop=True)
    try:
        validos = esquema.validate(df, lazy=True)
        fallas = pd.DataFrame(columns=["index", "column", "check", "failure_case"])
    except SchemaErrors as err:
        fallas = err.failure_cases.copy()
        de_esquema = fallas[fallas["index"].isna()]
        if not de_esquema.empty:
            raise PuertaCerrada(f"Falla de esquema: {de_esquema[['column', 'check']].to_dict('records')}") from err
        fallas["index"] = fallas["index"].astype(int)
        validos = esquema.validate(df.drop(index=sorted(fallas["index"].unique())), lazy=False)

    if fallas.empty:
        cuarentena = df.iloc[0:0].assign(motivo="", regla="", columna="", valor_que_fallo="")
    else:
        txt = lambda c: c.map(lambda v: "" if v is None or (isinstance(v, float) and pd.isna(v)) else str(v))
        f = fallas.assign(motivo=fallas["check"].map(_motivo), columna=txt(fallas["column"]).replace("", "(fila)"),
                          check=txt(fallas["check"]).map(lambda c: c.split("(")[0]),
                          failure_case=txt(fallas["failure_case"]))
        j = lambda s: " | ".join(dict.fromkeys(s))
        por_fila = f.groupby("index").agg(motivo=("motivo", j), regla=("check", j), columna=("columna", j),
                                          valor_que_fallo=("failure_case", j))
        cuarentena = df.loc[por_fila.index].join(por_fila)
    cuarentena = cuarentena.assign(corrida_utc=corrida)
    por_regla = ({} if fallas.empty else
                 fallas.drop_duplicates(["index", "check"])["check"].astype(str).map(lambda c: c.split("(")[0])
                 .value_counts().to_dict())
    resumen = {"corrida_utc": corrida, "citas_evaluadas": int(len(df)), "citas_validas": int(len(validos)),
               "citas_en_cuarentena": int(len(cuarentena)),
               "tasa_aprobacion": round(len(validos) / len(df), 4) if len(df) else None,
               "cuarentena_por_regla": por_regla}
    if escribir and len(cuarentena):
        config.CUARENTENA.mkdir(parents=True, exist_ok=True)
        destino = config.CUARENTENA / "cuarentena_citas.csv"
        nuevas = cuarentena
        if destino.exists():           # solo anexado, sin repetir lo que ya está en cuarentena
            previas = pd.read_csv(destino, dtype=str)
            llave = previas["sha256_bronce"] + "#" + previas["fila_bronce"].astype(float).astype(int).astype(str)
            mia = cuarentena["sha256_bronce"] + "#" + cuarentena["fila_bronce"].astype(int).astype(str)
            nuevas = cuarentena[~mia.isin(set(llave))]
        if len(nuevas):
            nuevas.to_csv(destino, mode="a", header=not destino.exists(), index=False)
    return validos.reset_index(drop=True), cuarentena, resumen
