"""Análisis de demanda de la peluquería y recomendaciones accionables.

Responde, con las tablas de Oro:
  1. ¿Cuántas citas e ingresos habrá en los próximos 6 meses?   (validación con origen móvil)
  2. ¿Qué días y horas se llenan y cuántas personas conviene tener por turno?
  3. ¿Qué mueve la demanda? temporada, quincena, canal (no_show), precios reales.
  4. ¿Cuánta competencia hay alrededor?                          (DENUE, si se capturó)

Escribe data/oro/{pronostico.csv, backtest.csv, personal_recomendado.csv},
data/reportes/analisis.json y docs/img/*.png.

Uso:  python -m peluqueria.src.analisis
"""
from __future__ import annotations

import json
import math
from itertools import product

import numpy as np
import pandas as pd
from scipy import stats

from . import config

H = config.HORIZONTE_MESES
AZUL, AZUL_CLARO, NARANJA, TINTA, TINTA2, REJILLA = "#1f6fc9", "#9ec5f0", "#f47230", "#191919", "#666666", "#e6e6e6"


# ------------------------------------------------------------------ modelos (los mismos de E4)
def ingenuo_estacional(y, h):
    return np.array([y[len(y) - 12 + (i % 12)] for i in range(h)])


def ingenuo_con_deriva(y, h):
    return ingenuo_estacional(y, h) * (y[-12:].sum() / y[-24:-12].sum())


def _hw(y, a, b, g, h, m=12, phi=0.98):
    nivel, tend = y[:m].mean(), (y[m:2 * m].mean() - y[:m].mean()) / m
    est, sse = list(y[:m] / nivel), 0.0
    for t in range(m, len(y)):
        s = est[t - m]
        sse += (y[t] - (nivel + phi * tend) * s) ** 2
        ant = nivel
        nivel = a * y[t] / s + (1 - a) * (nivel + phi * tend)
        tend = b * (nivel - ant) + (1 - b) * phi * tend
        est.append(g * y[t] / nivel + (1 - g) * s)
    return np.array([(nivel + sum(phi ** k for k in range(1, i + 1)) * tend) * est[len(y) - m + (i - 1) % m]
                     for i in range(1, h + 1)]), sse


def holt_winters(y, h):
    mejor = min(product([0.1, 0.2, 0.3, 0.5], [0.01, 0.05], [0.05, 0.1, 0.3]), key=lambda p: _hw(y, *p, h)[1])
    return _hw(y, *mejor, h)[0]


MODELOS = {"Mismo mes del año anterior (línea base)": ingenuo_estacional,
           "Mismo mes del año anterior con crecimiento": ingenuo_con_deriva,
           "Holt-Winters": holt_winters}


def backtest(s: pd.Series, minimo: int = 24) -> pd.DataFrame:
    y, filas = s.to_numpy(float), []
    for i in range(minimo - 1, len(y) - H):
        for nombre, f in MODELOS.items():
            p = f(y[:i + 1], H)
            for k in range(H):
                filas.append({"modelo": nombre, "origen": s.index[i].date(), "horizonte": k + 1,
                              "real": y[i + 1 + k], "pronostico": p[k], "error_rel": (y[i + 1 + k] - p[k]) / p[k]})
    return pd.DataFrame(filas)


def pronosticar(s: pd.Series, nombre: str) -> tuple[pd.DataFrame, dict]:
    bt = backtest(s)
    res = (bt.assign(ape=lambda d: 100 * (d["real"] - d["pronostico"]).abs() / d["real"])
           .groupby("modelo")["ape"].mean().sort_values())
    elegido = res.index[0]
    p = MODELOS[elegido](s.to_numpy(float), H)
    q = bt[bt["modelo"] == elegido].groupby("horizonte")["error_rel"].quantile([0.1, 0.9]).unstack()
    fechas = pd.date_range(s.index[-1] + pd.offsets.MonthBegin(), periods=H, freq="MS")
    out = pd.DataFrame({"mes": fechas.date, "variable": nombre, "pronostico": p.round(1),
                        "minimo_80": (p * (1 + q[0.1].to_numpy())).round(1),
                        "maximo_80": (p * (1 + q[0.9].to_numpy())).round(1),
                        "mismo_mes_anio_anterior": [s.get(f - pd.DateOffset(years=1), np.nan) for f in fechas]})
    out["cambio_anual_pct"] = (100 * (out["pronostico"] / out["mismo_mes_anio_anterior"] - 1)).round(1)
    met = {"modelo_elegido": elegido, "mape_por_modelo": res.round(2).to_dict(),
           "origenes": int(bt["origen"].nunique()), "pronosticos_por_modelo": int(len(bt) / len(MODELOS))}
    return out, met, bt.assign(variable=nombre)


# ------------------------------------------------------------------ patrones
def estacionalidad_mensual(d: pd.DataFrame) -> pd.Series:
    """Citas por día abierto, por mes del año, relativo al promedio (=100), sin tendencia."""
    a = d[d["abierto"]].copy()
    a["anio"] = a["fecha"].dt.year
    a["citas_rel"] = a["citas_atendidas"] / a.groupby("anio")["citas_atendidas"].transform("mean")
    f = a.groupby(a["fecha"].dt.month)["citas_rel"].mean()
    return (100 * f / f.mean()).round(1)


def efecto_quincena(d: pd.DataFrame) -> dict:
    a = d[d["abierto"]].copy()
    a["mes"] = a["fecha"].dt.to_period("M")
    a["esperado"] = a.groupby(["mes", "dia_semana"])["citas_atendidas"].transform("mean")
    a["rel"] = a["citas_atendidas"] / a["esperado"]
    q, r = a.loc[a["quincena"], "rel"], a.loc[~a["quincena"], "rel"]
    t = stats.mannwhitneyu(q, r, alternative="two-sided")
    return {"dias_quincena": int(len(q)), "dias_resto": int(len(r)),
            "diferencia_pct": round(100 * (q.mean() / r.mean() - 1), 1), "p_mann_whitney": float(t.pvalue)}


def no_show(p: pd.DataFrame, meses: int = 12) -> dict:
    ult = p[p["fecha"] > p["fecha"].max() - pd.DateOffset(months=meses)]
    agendadas = ult[ult["canal"] != "Sin cita"]
    tabla = pd.crosstab(agendadas["canal"], agendadas["estado"] == "no_show")
    chi = stats.chi2_contingency(tabla)
    por_canal = (100 * agendadas.groupby("canal")["estado"].apply(lambda s: (s == "no_show").mean())).round(1)
    por_dia = (100 * agendadas.groupby(agendadas["fecha"].dt.dayofweek)["estado"]
               .apply(lambda s: (s == "no_show").mean())).round(1)
    ticket = ult.loc[ult["estado"] == "atendida", "precio"].mean()
    n = int((ult["estado"] == "no_show").sum())
    return {"por_canal_pct": por_canal.to_dict(), "por_dia_pct": {config.DIAS_ES[k]: v for k, v in por_dia.items()},
            "chi2_p": float(chi.pvalue), "no_show_12m": n, "ingreso_perdido_estimado_12m": round(n * ticket, -2),
            "tasa_12m_pct": round(100 * n / len(agendadas), 1)}


def personal_recomendado(dh: pd.DataFrame, escala: float) -> pd.DataFrame:
    """Personas por hora = sillas ocupadas esperadas + 15 % de holgura, redondeado, sin pasar del máximo."""
    r = dh.copy()
    r["sillas_esperadas"] = (r["sillas_ocupadas_prom"] * escala).round(2)
    r["personal_recomendado"] = np.minimum(np.floor(r["sillas_esperadas"] * 1.15 + 0.5), config.NEGOCIO["sillas"]).astype(int)
    r["personal_recomendado"] = r["personal_recomendado"].clip(lower=1)
    return r[["dia_semana", "dia", "hora", "sillas_esperadas", "personal_recomendado", "ocupacion_pct"]]


# ------------------------------------------------------------------ figuras
def _estilo(ax):
    for l in ("top", "right"):
        ax.spines[l].set_visible(False)
    for l in ("left", "bottom"):
        ax.spines[l].set_color(REJILLA)
    ax.tick_params(colors=TINTA2, labelsize=9)
    ax.grid(axis="y", color=REJILLA, linewidth=0.8)
    ax.set_axisbelow(True)


def figuras(m, pron, dh, est, ns) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 10, "text.color": TINTA, "axes.labelcolor": TINTA2})
    config.IMG.mkdir(parents=True, exist_ok=True)

    fig, ax = plt.subplots(figsize=(8, 3.4), dpi=180)
    s = m.set_index("mes")["ingresos"] / 1000
    f = pron[pron["variable"] == "ingresos"]
    fx = pd.to_datetime(f["mes"])
    ax.fill_between(fx, f["minimo_80"] / 1000, f["maximo_80"] / 1000, color=AZUL, alpha=0.18, lw=0, label="Rango probable (80 %)")
    ax.plot(s.index, s.values, color=AZUL, lw=2, label="Ingresos registrados")
    ax.plot([s.index[-1], *fx], [s.iloc[-1], *(f["pronostico"] / 1000)], color=AZUL, lw=2, ls=(0, (4, 2)), label="Pronóstico")
    ax.set_ylabel("Miles de pesos al mes")
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    _estilo(ax)
    fig.tight_layout()
    fig.savefig(config.IMG / "pronostico_ingresos.png")
    plt.close(fig)

    piv = dh.pivot(index="dia_semana", columns="hora", values="ocupacion_pct")
    fig, ax = plt.subplots(figsize=(8, 3.2), dpi=180)
    im = ax.imshow(piv.values, cmap="Blues", vmin=0, vmax=100, aspect="auto")
    ax.set_yticks(range(len(piv.index)), [config.DIAS_ES[i] for i in piv.index])
    ax.set_xticks(range(len(piv.columns)), [f"{h}:00" for h in piv.columns], rotation=0, fontsize=8)
    for i in range(piv.shape[0]):
        for j in range(piv.shape[1]):
            v = piv.values[i, j]
            if not np.isnan(v):
                ax.text(j, i, f"{v:.0f}", ha="center", va="center", fontsize=7.5, color="white" if v > 60 else TINTA)
    cb = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02)
    cb.set_label("% de sillas ocupadas", fontsize=8)
    cb.outline.set_visible(False)
    for l in ax.spines.values():
        l.set_visible(False)
    fig.tight_layout()
    fig.savefig(config.IMG / "ocupacion_dia_hora.png")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 2.8), dpi=180)
    ax.bar([config.MESES_ES[i - 1] for i in est.index], est.values - 100, bottom=100, width=0.62,
           color=[AZUL if v >= 100 else AZUL_CLARO for v in est.values], edgecolor="white", lw=2)
    ax.axhline(100, color=TINTA2, lw=0.8)
    for i, v in zip(range(12), est.values):
        if v in (est.max(), est.min()):
            ax.text(i, v + (1.5 if v > 100 else -1.5), f"{v:.0f}", ha="center", va="bottom" if v > 100 else "top", fontsize=9)
    ax.set_ylim(min(est.min() - 8, 85), est.max() + 8)
    ax.set_ylabel("Mes promedio = 100")
    _estilo(ax)
    fig.tight_layout()
    fig.savefig(config.IMG / "temporada.png")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6, 2.6), dpi=180)
    c = pd.Series(ns["por_canal_pct"]).sort_values()
    ax.barh(c.index, c.values, color=AZUL, height=0.55, edgecolor="white")
    for i, v in enumerate(c.values):
        ax.text(v + 0.15, i, f"{v:.1f} %", va="center", fontsize=9)
    ax.set_xlabel("% de citas agendadas que no llegaron (últimos 12 meses)")
    ax.grid(axis="x", color=REJILLA)
    for l in ("top", "right"):
        ax.spines[l].set_visible(False)
    ax.tick_params(colors=TINTA2, labelsize=9)
    fig.tight_layout()
    fig.savefig(config.IMG / "no_show_canal.png")
    plt.close(fig)


# ------------------------------------------------------------------ recomendaciones
MESES_LARGOS = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
                "noviembre", "diciembre"]


def _lista(xs: list[str]) -> str:
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " y " + xs[-1]


def _franja(x) -> str:
    plural = {"Sábado": "sábados", "Domingo": "domingos"}.get(x.dia, x.dia.lower())
    return f"{plural} a las {x.hora}:00"


def recomendaciones(r: dict, dh: pd.DataFrame, pers: pd.DataFrame) -> list[dict]:
    """Cada recomendación: un título corto, el porqué en palabras sencillas y qué hacer."""
    out = []
    pi = r["pronostico"]["ingresos"]
    pico = max(pi, key=lambda x: x["pronostico"])
    f = pd.Timestamp(pico["mes"])
    out.append({
        "titulo": f"Prepárate para {MESES_LARGOS[f.month - 1]}",
        "por_que": (f"Es el mes más fuerte de los próximos seis: se esperan unos ${pico['pronostico']:,.0f}, "
                    f"{abs(pico['cambio_anual_pct']):.0f} % {'más' if pico['cambio_anual_pct'] >= 0 else 'menos'} "
                    "que el mismo mes del año pasado."),
        "que_hacer": "Compra tinte y producto con tiempo, confirma que todo el personal trabaje y abre más espacios en la agenda.",
    })
    altos = r.get("meses_casi_llenos", [])
    if altos:
        out.append({
            "titulo": "En temporada alta ya no cabe más gente",
            "por_que": f"En {_lista(altos)} se usaron 80 o más de cada 100 horas de silla disponibles.",
            "que_hacer": "Para esas fechas considera abrir el lunes, alargar el horario o sumar a alguien por turnos.",
        })
    llenas = dh[dh["ocupacion_pct"] >= 85].sort_values("ocupacion_pct", ascending=False).head(3)
    if len(llenas):
        out.append({
            "titulo": "Horas en que se llena el local",
            "por_que": (f"Los {_lista([_franja(x) for x in llenas.itertuples()])} casi todas las sillas están "
                        "ocupadas."),
            "que_hacer": "Ten a todo el personal en esas horas y no agendes ahí servicios largos como mechas o keratina.",
        })
    valle = dh[(dh["ocupacion_pct"] < 35)].sort_values("ocupacion_pct").head(3)
    if len(valle):
        out.append({
            "titulo": "Horas con sillas vacías",
            "por_que": (f"Los {_lista([_franja(x) for x in valle.itertuples()])} se usa menos de un tercio de las "
                        "sillas."),
            "que_hacer": "Ofrece ahí promociones (2×1 en barba, descuento a estudiantes) o agenda los servicios de color, que tardan más.",
        })
    ns = r["no_show"]
    peor = max(ns["por_canal_pct"], key=ns["por_canal_pct"].get)
    out.append({
        "titulo": "Citas que no llegan",
        "por_que": (f"En el último año no llegaron {ns['no_show_12m']} citas, unos ${ns['ingreso_perdido_estimado_12m']:,.0f} "
                    f"que no entraron. Las que más fallan son las agendadas por {peor} "
                    f"({round(ns['por_canal_pct'][peor])} de cada 100)."),
        "que_hacer": "Confirma cada cita por mensaje un día antes y pide anticipo en servicios de más de una hora.",
    })
    q = r["quincena"]
    if q["p_mann_whitney"] < 0.05 and q["diferencia_pct"] > 0:
        out.append({
            "titulo": "La quincena sí se nota",
            "por_que": f"En días de quincena llegan {q['diferencia_pct']:.0f} % más clientes que en días parecidos.",
            "que_hacer": "Lanza tus promociones fuera de quincena, cuando hay sillas libres; en quincena no hace falta descontar.",
        })
    t = r["precios"]
    if t.get("ticket_real_cambio_anual_pct") is not None and t["ticket_real_cambio_anual_pct"] < 0:
        out.append({
            "titulo": "Tus precios se quedaron atrás",
            "por_que": (f"Quitando la inflación, cada cita te deja {abs(t['ticket_real_cambio_anual_pct']):.1f} % menos "
                        "que hace un año."),
            "que_hacer": "Revisa tu lista de precios en enero: sube al menos lo que subió la inflación.",
        })
    c = r.get("competencia", {})
    if c.get("disponible"):
        a5 = c["anillos"].get("500m", {})
        out.append({
            "titulo": "Mucha competencia cerca",
            "por_que": (f"Hay {a5.get('establecimientos', 0)} salones y peluquerías a menos de 5 cuadras y "
                        f"{a5.get('altas_ultimos_24m', 0)} abrieron en los últimos dos años."),
            "que_hacer": "Destaca por especialidad, puntualidad y trato, no solo por precio.",
        })
    return out


def main() -> dict:
    o = config.ORO
    m = pd.read_csv(o / "mensual.csv", parse_dates=["mes"])
    d = pd.read_csv(o / "diario.csv", parse_dates=["fecha"])
    dh = pd.read_csv(o / "dia_hora.csv")
    p = pd.read_csv(config.PLATA / "citas.csv", parse_dates=["fecha"])
    rep = json.loads((config.REPORTES / "reporte_pipeline.json").read_text(encoding="utf-8"))
    mc = m[m["mes_completo"]].set_index("mes")

    pron, met, bts = [], {}, []
    for var in ("citas_atendidas", "ingresos"):
        f, mt, bt = pronosticar(mc[var], "citas" if var == "citas_atendidas" else "ingresos")
        pron.append(f)
        bts.append(bt)
        met[f.iloc[0]["variable"]] = mt
    pron = pd.concat(pron, ignore_index=True)
    pron.to_csv(o / "pronostico.csv", index=False)
    pd.concat(bts).to_csv(o / "backtest.csv", index=False)

    ult12 = mc.iloc[-12:]
    prox = pron[pron["variable"] == "citas"].iloc[0]
    mes_prox = pd.Timestamp(prox["mes"])
    mismo_mes = mc.loc[mc.index.month == mes_prox.month, "citas_por_dia"]
    dias_prox = sum(1 for f in pd.date_range(mes_prox, mes_prox + pd.offsets.MonthEnd(0))
                    if config.horario(f.dayofweek) is not None)
    escala = (prox["pronostico"] / dias_prox) / ult12["citas_por_dia"].mean()
    pers = personal_recomendado(dh, escala)
    pers.to_csv(o / "personal_recomendado.csv", index=False)

    est = estacionalidad_mensual(d)
    ns = no_show(p)
    ticket = mc["ticket_real"] if "ticket_real" in mc and mc["ticket_real"].notna().sum() > 13 else None
    precios = {"ticket_promedio_ultimo_mes": round(float(mc["ticket_promedio"].iloc[-1]), 1)}
    if ticket is not None:
        t = ticket.dropna()
        precios["ticket_real_cambio_anual_pct"] = round(100 * (t.iloc[-1] / t.iloc[-13] - 1), 1)
        precios["pesos_de"] = rep["oro"]["pesos_reales_de"]
    serv = pd.read_csv(o / "servicios_mensual.csv", parse_dates=["mes"])
    s12 = serv[serv["mes"] > serv["mes"].max() - pd.DateOffset(months=12)].groupby("servicio")["ingresos"].sum()
    resultado = {
        "datos_de_ejemplo": rep["datos_de_ejemplo"],
        "periodo": {"desde": str(mc.index.min().date()), "hasta": str(mc.index.max().date()), "meses": int(len(mc))},
        "ultimos_12_meses": {"citas": int(ult12["citas_atendidas"].sum()), "ingresos": float(ult12["ingresos"].sum()),
                             "ocupacion_pct": round(float(ult12["ocupacion_pct"].mean()), 1),
                             "citas_por_dia": round(float(ult12["citas_por_dia"].mean()), 1),
                             "ingresos_por_servicio_pct": (100 * s12 / s12.sum()).round(1).sort_values(ascending=False).to_dict()},
        "pronostico": {v: pron[pron["variable"] == v].assign(mes=lambda x: x["mes"].astype(str)).to_dict("records")
                       for v in ("citas", "ingresos")},
        "validacion": met,
        "proximo_mes": {"mes": str(mes_prox.date()), "citas_por_dia_esperadas": round(prox["pronostico"] / dias_prox, 1),
                        "mismo_mes_historico_por_dia": round(float(mismo_mes.mean()), 1) if len(mismo_mes) else None,
                        "escala_vs_ultimos_12m": round(float(escala), 3)},
        "temporada": {config.MESES_ES[k - 1]: v for k, v in est.items()},
        "dia_semana_citas_prom": {config.DIAS_ES[k]: round(v, 1) for k, v in
                                  d[d["abierto"]].groupby("dia_semana")["citas_atendidas"].mean().items()},
        "quincena": efecto_quincena(d),
        "no_show": ns,
        "precios": precios,
        "clientes": pd.read_csv(o / "clientes.csv").iloc[0].to_dict(),
        "competencia": rep.get("competencia", {}),
    }
    resultado["meses_casi_llenos"] = [f"{config.MESES_ES[f.month - 1]} {f.year}"
                                      for f, v in ult12["ocupacion_pct"].items() if v >= 80]
    resultado["recomendaciones"] = recomendaciones(resultado, dh, pers)
    (config.REPORTES / "analisis.json").write_text(json.dumps(resultado, ensure_ascii=False, indent=2, default=str),
                                                   encoding="utf-8")
    figuras(m, pron, dh, est, ns)
    return resultado


if __name__ == "__main__":
    r = main()
    print(json.dumps({k: r[k] for k in ("validacion", "proximo_mes", "quincena", "recomendaciones")},
                     ensure_ascii=False, indent=1, default=str))
