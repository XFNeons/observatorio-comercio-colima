"""Genera exportaciones de citas SINTÉTICAS (realistas pero ficticias) en la capa Bronce.

Sirve para probar y demostrar el observatorio mientras la peluquería junta sus registros reales.
Cuando existan, basta con borrar los archivos `ejemplo_*.csv` de data/bronce/citas/ y poner ahí
las exportaciones reales con las columnas de plantilla/citas_plantilla.csv.

Lo que imita a propósito:
  * demanda por día de la semana, hora, mes (agosto, mayo y diciembre altos) y quincena;
  * aumentos de precio cada enero, propinas, cancelaciones y clientes que no llegan (no_show);
  * clientes recurrentes con identificador seudónimo (nunca nombres ni teléfonos);
  * errores típicos de captura (precio con "$", fechas dd/mm/aaaa, servicio mal escrito,
    hora fuera de horario, precio negativo, id repetido) y exportaciones que se traslapan,
    para que la Puerta de Calidad tenga algo que detectar.

Uso:  python -m peluqueria.src.generar_ejemplo [--desde 2022-12-01 --hasta 2026-11-30 --semilla 7]
"""
from __future__ import annotations

import argparse
import math

import numpy as np
import pandas as pd

from . import config

FACTOR_DIA = {1: 0.75, 2: 0.80, 3: 0.92, 4: 1.15, 5: 1.50, 6: 0.70}          # martes..domingo
FACTOR_MES = {1: 0.80, 2: 0.82, 3: 0.95, 4: 0.97, 5: 1.08, 6: 0.94, 7: 1.02, 8: 1.16, 9: 0.97,
              10: 0.96, 11: 1.05, 12: 1.30}
MEZCLA_BASE = {"Corte caballero": 30, "Corte dama": 14, "Corte infantil": 8, "Barba": 6, "Corte y barba": 14,
               "Tinte": 8, "Mechas o rayitos": 4, "Tratamiento o keratina": 3, "Peinado": 6,
               "Alaciado o planchado": 7}
FERIADOS = {(1, 1), (9, 16), (12, 25)}
HORA_PESO = {9: 0.6, 10: 0.9, 11: 1.3, 12: 1.3, 13: 1.0, 14: 0.6, 15: 0.7, 16: 0.9, 17: 1.3, 18: 1.4, 19: 0.9}


def _es_quincena(f: pd.Timestamp) -> bool:
    return f.day in (14, 15, 16, 1, 2) or f.day == f.days_in_month or f.day == f.days_in_month - 1


def _mezcla(mes: int) -> tuple[list[str], np.ndarray]:
    m = dict(MEZCLA_BASE)
    if mes == 8:
        m["Corte infantil"] *= 2.6
    if mes in (5, 12):
        for s in ("Peinado", "Tinte", "Mechas o rayitos", "Alaciado o planchado"):
            m[s] *= 1.7
    if mes in (11, 12):
        m["Tratamiento o keratina"] *= 1.4
    nombres = list(m)
    p = np.array([m[n] for n in nombres], dtype=float)
    return nombres, p / p.sum()


def _precio(servicio: str, fecha: pd.Timestamp) -> float:
    base = config.NEGOCIO["servicios"][servicio]["precio"]
    return float(round(base / (1.055 ** (2026 - fecha.year)) / 10) * 10)


def generar(desde: str = "2022-12-01", hasta: str = "2026-11-30", semilla: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(semilla)
    servicios = config.NEGOCIO["servicios"]
    sillas = config.NEGOCIO["sillas"]
    filas, clientes, siguiente_cliente, id_cita = [], [], 1, 10000
    inicio = pd.Timestamp(desde)
    for f in pd.date_range(desde, hasta, freq="D"):
        h = config.horario(f.dayofweek)
        if h is None or (f.month, f.day) in FERIADOS:
            continue
        anios = (f - inicio).days / 365.25
        lam = 21 * FACTOR_DIA[f.dayofweek] * FACTOR_MES[f.month] * (1.07 ** anios)
        lam *= 1.12 if _es_quincena(f) else 1.0
        lam *= 1.15 if (f.month == 12 and f.day >= 18) else 1.0
        lam *= 1.25 if (f.month == 5 and 8 <= f.day <= 10) else 1.0
        n = rng.poisson(lam)
        nombres, p = _mezcla(f.month)
        personal = config.NEGOCIO["personal"] if f >= pd.Timestamp("2024-03-01") else config.NEGOCIO["personal"][:2]
        capacidad = len(personal) * (h[1] - h[0]) * 0.92
        usados = 0
        ocupado = np.zeros((h[1] - h[0]) // 15 + 1, dtype=int)
        horas = [x for x in HORA_PESO if h[0] <= x * 60 < h[1]]
        pesos = np.array([HORA_PESO[x] * (1.25 if f.dayofweek == 5 and x < 14 else 1) for x in horas])
        pesos /= pesos.sum()
        efectivo = 0.66 - 0.04 * anios
        for _ in range(n):
            serv = nombres[rng.choice(len(nombres), p=p)]
            dur = servicios[serv]["duracion_min"]
            if usados + dur > capacidad:
                break
            ini = None
            for _intento in range(15):           # la cita debe caber: no más citas simultáneas que personal
                hora = horas[rng.choice(len(horas), p=pesos)]
                cand = max(min(hora * 60 + int(rng.choice([0, 15, 30, 45])), h[1] - dur), h[0])
                cand -= cand % 15
                bloques = range((cand - h[0]) // 15, (cand - h[0] + dur + 14) // 15)
                if all(ocupado[b] < len(personal) for b in bloques if b < len(ocupado)):
                    ini = cand
                    break
            if ini is None:
                continue
            canal = rng.choice(config.NEGOCIO["canales"], p=[0.52, 0.30, 0.10, 0.08])
            if canal == "Sin cita" or rng.random() < 0.35:
                cliente = ""
            elif clientes and rng.random() < 0.72:
                cliente = clientes[int(rng.integers(0, len(clientes)))]
            else:
                cliente = f"C-{siguiente_cliente:04d}"
                clientes.append(cliente)
                siguiente_cliente += 1
            p_no = {"WhatsApp": 0.055, "Teléfono": 0.045, "Redes sociales": 0.09, "Sin cita": 0.0}[canal]
            p_no *= 1.3 if f.dayofweek == 5 else 1.0
            p_can = 0.0 if canal == "Sin cita" else 0.05
            u = rng.random()
            estado = "no_show" if u < p_no else "cancelada" if u < p_no + p_can else "atendida"
            if estado == "atendida":
                precio = _precio(serv, f)
                propina = float(round(precio * rng.uniform(0.08, 0.2) / 5) * 5) if rng.random() < 0.35 else 0.0
                pago = rng.choice(config.NEGOCIO["metodos_pago"],
                                  p=[efectivo, (1 - efectivo) * 0.55, (1 - efectivo) * 0.45])
                usados += dur
                for b in range((ini - h[0]) // 15, (ini - h[0] + dur + 14) // 15):
                    if b < len(ocupado):
                        ocupado[b] += 1
            else:
                precio, propina, pago = 0.0, 0.0, ""
            id_cita += 1
            filas.append({"id_cita": id_cita, "fecha": f.strftime("%Y-%m-%d"),
                          "hora_inicio": f"{ini // 60:02d}:{ini % 60:02d}", "servicio": serv,
                          "estilista": personal[int(rng.integers(0, len(personal)))], "cliente_id": cliente,
                          "canal": canal, "estado": estado, "precio": f"{precio:.0f}", "propina": f"{propina:.0f}",
                          "metodo_pago": pago})
    df = pd.DataFrame(filas).sort_values(["fecha", "hora_inicio", "id_cita"]).reset_index(drop=True)
    return _ensuciar(df, rng)


def _ensuciar(df: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    """Errores de captura típicos (≈0.3 % de las filas) para ejercitar la Puerta de Calidad."""
    df = df.copy()
    n = len(df)
    elegir = lambda k: rng.choice(n, size=k, replace=False)
    i = elegir(40)
    df.loc[i[:15], "precio"] = df.loc[i[:15], "precio"].map(lambda v: f"${float(v):,.2f}")       # se limpia: válido
    df.loc[i[15:22], "servicio"] = df.loc[i[15:22], "servicio"].str.upper() + " "               # se normaliza: válido
    df.loc[i[22:26], "servicio"] = "Corte cabaero"                                               # cuarentena
    df.loc[i[26:30], "hora_inicio"] = "21:30"                                                    # cuarentena
    df.loc[i[30:33], "precio"] = "-150"                                                          # cuarentena
    df.loc[i[33:36], "precio"] = "15000"                                                         # cuarentena
    df.loc[i[36:38], "estilista"] = "Estilista Z"                                                # cuarentena
    df.loc[i[38:40], "fecha"] = "2025-02-31"                                                     # cuarentena
    dup = df.iloc[elegir(3)].copy()                                                              # id repetido
    dup["precio"] = "999"
    return pd.concat([df, dup], ignore_index=True)


def escribir_exportaciones(df: pd.DataFrame) -> list[str]:
    """Una exportación por mes; cada una repite los últimos 3 días del mes anterior (traslape)
    y las de 2023 vienen de Excel con fechas dd/mm/aaaa."""
    config.asegurar_carpetas()
    for viejo in config.BRONCE_CITAS.glob("ejemplo_*.csv"):
        viejo.unlink()
    fechas = pd.to_datetime(df["fecha"], errors="coerce")
    escritos = []
    for mes in sorted(fechas.dt.to_period("M").dropna().unique()):
        ini = mes.start_time - pd.Timedelta(days=3)
        sel = df[(fechas >= ini) & (fechas <= mes.end_time)]
        if mes == pd.Period("2025-02", "M"):
            sel = pd.concat([sel, df[df["fecha"] == "2025-02-31"]])
        sel = sel.copy()
        if mes.year == 2023:
            f = pd.to_datetime(sel["fecha"], errors="coerce")
            sel["fecha"] = f.dt.strftime("%d/%m/%Y").where(f.notna(), sel["fecha"])
        ruta = config.BRONCE_CITAS / f"ejemplo_{mes}.csv"
        sel.to_csv(ruta, index=False, encoding="utf-8")
        escritos.append(ruta.name)
    return escritos


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--desde", default="2022-12-01")
    ap.add_argument("--hasta", default="2026-11-30")
    ap.add_argument("--semilla", type=int, default=7)
    a = ap.parse_args()
    df = generar(a.desde, a.hasta, a.semilla)
    archivos = escribir_exportaciones(df)
    print(f"{len(df):,} citas sintéticas en {len(archivos)} exportaciones ({archivos[0]} … {archivos[-1]})")


if __name__ == "__main__":
    main()
