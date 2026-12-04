"""E4 · Respuestas a las tres preguntas analíticas del observatorio.

Lee solo la capa Oro/Plata que produce E1 y escribe:
  E4/e4/data/pronostico.csv        pronóstico a 6 meses con intervalo del 80 %
  E4/e4/data/backtest.csv          errores de cada modelo por origen y horizonte
  E4/e4/data/resultados.json       métricas y pruebas usadas en el reporte final
  E4/e4/docs/E4/img/*.png          figuras del reporte y del pitch

Uso (desde E4/e4):  python -m src.analisis
Solo usa numpy, pandas, scipy y matplotlib (las mismas dependencias de E1).
"""
from __future__ import annotations

import json
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

RAIZ = Path(__file__).resolve().parents[3]
E1 = RAIZ / "E1" / "e1" / "data"
SALIDA = RAIZ / "E4" / "e4" / "data"
IMG = RAIZ / "E4" / "e4" / "docs" / "E4" / "img"

HORIZONTE = 6
PANDEMIA = ("2020-03-01", "2021-12-01")   # meses con crecimientos anuales distorsionados
COLOR = {"Colima": "#257de0", "Jalisco": "#f47230", "Michoacán": "#00b894", "Nayarit": "#d28e05"}
TINTA, TINTA2, REJILLA = "#191919", "#666666", "#e6e6e6"


# ---------------------------------------------------------------- datos
def serie_estatal(entidad: str = "colima") -> pd.Series:
    """Índice mensual de ingresos (EMEC, 2018=100) desde 2008, tomado de Plata."""
    plata = pd.read_csv(E1 / "plata" / "plata_largo.csv", parse_dates=["fecha"])
    s = plata[plata["serie"] == f"emec_menor_ingresos_{entidad}"]
    s = s.drop_duplicates("fecha", keep="last").set_index("fecha")["valor"].astype(float)
    return s.sort_index().asfreq("MS")


def panel_colima() -> pd.DataFrame:
    return pd.read_csv(E1 / "oro" / "panel_colima_mensual.csv", parse_dates=["fecha"])


def panel_entidades() -> pd.DataFrame:
    return pd.read_csv(E1 / "oro" / "panel_entidades.csv", parse_dates=["fecha"])


# ---------------------------------------------------------------- modelos
def ingenuo_estacional(y: np.ndarray, h: int) -> np.ndarray:
    return np.array([y[len(y) - 12 + (i % 12)] for i in range(h)])


def ingenuo_con_deriva(y: np.ndarray, h: int) -> np.ndarray:
    """Mismo mes del año anterior × crecimiento de los últimos 12 meses."""
    g = y[-12:].sum() / y[-24:-12].sum()
    return ingenuo_estacional(y, h) * g


def _hw(y: np.ndarray, a: float, b: float, g: float, h: int, m: int = 12):
    """Holt-Winters multiplicativo con tendencia aditiva amortiguada (phi=0.98)."""
    phi = 0.98
    nivel = y[:m].mean()
    tend = (y[m:2 * m].mean() - y[:m].mean()) / m
    est = list(y[:m] / nivel)
    sse = 0.0
    for t in range(m, len(y)):
        s = est[t - m]
        pred = (nivel + phi * tend) * s
        sse += (y[t] - pred) ** 2
        nivel_ant = nivel
        nivel = a * y[t] / s + (1 - a) * (nivel + phi * tend)
        tend = b * (nivel - nivel_ant) + (1 - b) * phi * tend
        est.append(g * y[t] / nivel + (1 - g) * s)
    pron = []
    for i in range(1, h + 1):
        amort = sum(phi ** k for k in range(1, i + 1))
        pron.append((nivel + amort * tend) * est[len(y) - m + (i - 1) % m])
    return np.array(pron), sse


REJILLA_HW = list(product([0.1, 0.2, 0.3, 0.5], [0.01, 0.05], [0.05, 0.1, 0.3]))


def holt_winters(y: np.ndarray, h: int) -> np.ndarray:
    """Elige alfa, beta y gamma por error cuadrático dentro de la muestra."""
    mejor = min(REJILLA_HW, key=lambda p: _hw(y, *p, h)[1])
    return _hw(y, *mejor, h)[0]


def regresion_estacional(y: np.ndarray, h: int, meses: np.ndarray) -> np.ndarray:
    """log(y) ~ tendencia + 12 meses, ajustada con los últimos 5 años."""
    n = min(60, len(y))
    yy = np.log(y[-n:])
    t = np.arange(n)
    mm = meses[len(y) - n:len(y)]

    def diseno(tt, mes):
        x = np.zeros((len(tt), 13))
        x[:, 0] = tt
        x[np.arange(len(tt)), 1 + (mes - 1)] = 1
        return x

    beta, *_ = np.linalg.lstsq(diseno(t, mm), yy, rcond=None)
    tf = np.arange(n, n + h)
    mf = ((mm[-1] + np.arange(1, h + 1) - 1) % 12) + 1
    return np.exp(diseno(tf, mf) @ beta)


MODELOS = {
    "Ingenuo estacional (línea base)": lambda y, h, m: ingenuo_estacional(y, h),
    "Ingenuo estacional con deriva": lambda y, h, m: ingenuo_con_deriva(y, h),
    "Holt-Winters multiplicativo": lambda y, h, m: holt_winters(y, h),
    "Regresión log con tendencia y meses": regresion_estacional,
}


def backtest(serie: pd.Series, desde: str = "2022-09-01") -> pd.DataFrame:
    """Origen móvil: para cada mes T se ajusta con datos ≤ T y se pronostican T+1..T+6."""
    s = serie.dropna()
    y, meses = s.to_numpy(), s.index.month.to_numpy()
    filas = []
    origenes = [i for i, f in enumerate(s.index) if f >= pd.Timestamp(desde) and i + HORIZONTE < len(s)]
    for i in origenes:
        for nombre, f in MODELOS.items():
            p = f(y[:i + 1], HORIZONTE, meses[:i + 1])
            for k in range(HORIZONTE):
                real = y[i + 1 + k]
                filas.append({"modelo": nombre, "origen": s.index[i].date(), "horizonte": k + 1,
                              "fecha": s.index[i + 1 + k].date(), "real": real, "pronostico": p[k],
                              "error_rel": (real - p[k]) / p[k]})
    return pd.DataFrame(filas)


def resumen_backtest(bt: pd.DataFrame) -> pd.DataFrame:
    r = (bt.assign(ape=lambda d: (d["real"] - d["pronostico"]).abs() / d["real"] * 100)
         .groupby("modelo")["ape"].agg(MAPE="mean", MdAPE="median", peor="max", n="size"))
    base = r.loc["Ingenuo estacional (línea base)", "MAPE"]
    r["mejora_vs_base_pct"] = (1 - r["MAPE"] / base) * 100
    return r.sort_values("MAPE")


def pronostico_final(serie: pd.Series, bt: pd.DataFrame, modelo: str) -> pd.DataFrame:
    s = serie.dropna()
    p = MODELOS[modelo](s.to_numpy(), HORIZONTE, s.index.month.to_numpy())
    fechas = pd.date_range(s.index[-1] + pd.offsets.MonthBegin(), periods=HORIZONTE, freq="MS")
    e = bt[bt["modelo"] == modelo]
    q = e.groupby("horizonte")["error_rel"].quantile([0.1, 0.9]).unstack()
    ant = [s.get(f - pd.DateOffset(years=1), np.nan) for f in fechas]
    return pd.DataFrame({
        "fecha": fechas.date, "horizonte": range(1, HORIZONTE + 1), "pronostico": p,
        "limite_inferior_80": p * (1 + q[0.1].to_numpy()), "limite_superior_80": p * (1 + q[0.9].to_numpy()),
        "mismo_mes_anio_anterior": ant, "crec_anual_esperado_pct": (p / np.array(ant) - 1) * 100,
        "modelo": modelo})


# ---------------------------------------------------------------- estacionalidad
def factores_estacionales(serie: pd.Series) -> pd.Series:
    """Razón a la media móvil centrada 2×12, promedio por mes, sin 2020-2021."""
    s = serie.dropna()
    mm = s.rolling(12, center=True).mean().rolling(2).mean().shift(-1)
    r = (s / mm).dropna()
    r = r[(r.index.year < 2020) | (r.index.year > 2021)]
    f = r.groupby(r.index.month).mean()
    return (f / f.mean() * 100).rename("indice_estacional")


# ---------------------------------------------------------------- factores (E2)
def _ols(y, x):
    beta, *_ = np.linalg.lstsq(x, y, rcond=None)
    res = y - x @ beta
    return beta, res


def anova_factorial(p: pd.DataFrame) -> dict:
    """ANOVA de dos vías tipo II con interacción: crecimiento anual ~ temporada × TIIE."""
    d = p.dropna(subset=["ingresos_crec_anual", "temporada", "tiie_nivel"]).copy()
    d = d[(d["fecha"] < PANDEMIA[0]) | (d["fecha"] > PANDEMIA[1])]
    y = d["ingresos_crec_anual"].to_numpy()
    a = (d["temporada"] == "alta").astype(float).to_numpy()
    b = (d["tiie_nivel"] == "alta").astype(float).to_numpy()
    uno = np.ones_like(y)
    completo = np.column_stack([uno, a, b, a * b])
    _, r_c = _ols(y, completo)
    sse_c, gl_c = (r_c ** 2).sum(), len(y) - 4
    filas = {}
    for nombre, x_red in {"temporada": np.column_stack([uno, b]), "tiie": np.column_stack([uno, a]),
                          "interaccion": np.column_stack([uno, a, b])}.items():
        x_ref = np.column_stack([uno, a, b]) if nombre != "interaccion" else completo
        _, r_red = _ols(y, x_red)
        _, r_ref = _ols(y, x_ref)
        ss = (r_red ** 2).sum() - (r_ref ** 2).sum()
        f = ss / (sse_c / gl_c)
        filas[nombre] = {"SS": round(ss, 2), "F": round(f, 2), "p": float(stats.f.sf(f, 1, gl_c))}
    celdas = (d.groupby(["temporada", "tiie_nivel"])["ingresos_crec_anual"]
              .agg(["mean", "std", "size"]).round(2).reset_index())
    return {
        "meses": int(len(y)), "excluye": f"{PANDEMIA[0][:7]} a {PANDEMIA[1][:7]}",
        "efectos": filas, "celdas": celdas.to_dict("records"),
        "shapiro_p_residuos": float(stats.shapiro(r_c).pvalue),
        "levene_p": float(stats.levene(*[g["ingresos_crec_anual"] for _, g in d.groupby(["temporada", "tiie_nivel"])]).pvalue),
        "autocorrelacion_residuos_lag1": float(pd.Series(r_c).autocorr(1)),
    }


def regresion_factores(p: pd.DataFrame) -> dict:
    """Crecimiento anual ~ TIIE + inflación + var. anual del tipo de cambio, con errores Newey-West."""
    d = p.sort_values("fecha").copy()
    d["tc_var_anual"] = d["tipo_cambio"].pct_change(12, fill_method=None) * 100
    d = d.dropna(subset=["ingresos_crec_anual", "tiie", "inflacion_anual", "tc_var_anual"])
    d = d[(d["fecha"] < PANDEMIA[0]) | (d["fecha"] > PANDEMIA[1])]
    nombres = ["constante", "tiie", "inflacion_anual", "tc_var_anual"]
    x = np.column_stack([np.ones(len(d))] + [d[c].to_numpy() for c in nombres[1:]])
    y = d["ingresos_crec_anual"].to_numpy()
    beta, res = _ols(y, x)
    n, k, lags = len(y), x.shape[1], 12
    xtx_inv = np.linalg.inv(x.T @ x)
    u = x * res[:, None]
    s = u.T @ u
    for l in range(1, lags + 1):
        w = 1 - l / (lags + 1)
        g = u[l:].T @ u[:-l]
        s += w * (g + g.T)
    se = np.sqrt(np.diag(xtx_inv @ s @ xtx_inv))
    t = beta / se
    r2 = 1 - (res ** 2).sum() / ((y - y.mean()) ** 2).sum()
    return {"meses": int(n), "r2": round(float(r2), 3), "coeficientes": {
        c: {"beta": round(float(b), 3), "se_nw": round(float(e), 3), "p": float(2 * stats.t.sf(abs(tt), n - k))}
        for c, b, e, tt in zip(nombres, beta, se, t)}}


# ---------------------------------------------------------------- comparación regional (E3)
def comparacion_regional(e: pd.DataFrame) -> dict:
    d = e.dropna(subset=["ingresos_crec_anual"])
    d = d[(d["fecha"] < PANDEMIA[0]) | (d["fecha"] > PANDEMIA[1])]
    resumen = d.groupby("entidad")["ingresos_crec_anual"].agg(["mean", "median", "std", "size"]).round(2)
    kw = stats.kruskal(*[g["ingresos_crec_anual"] for _, g in d.groupby("entidad")])
    ancho = e.pivot_table(index="fecha", columns="entidad", values="ingresos")
    base = ancho.loc["2019-01-01":"2019-12-01"].mean()
    ult = ancho.dropna().iloc[-12:].mean()
    crec = ancho.pivot_table if False else None
    cr = e.pivot_table(index="fecha", columns="entidad", values="ingresos_crec_anual").dropna()
    corr = cr.corr()["Colima"].drop("Colima").round(2)
    ult_anio = cr.loc[cr.index >= cr.index.max() - pd.DateOffset(months=11)].mean().round(2)
    vol = d.groupby("entidad")["ingresos_crec_anual"].std().round(2)
    return {
        "crec_anual_sin_pandemia": resumen.reset_index().to_dict("records"),
        "kruskal_wallis": {"H": round(float(kw.statistic), 2), "p": float(kw.pvalue)},
        "cambio_vs_2019_pct": ((ult / base - 1) * 100).round(1).to_dict(),
        "crec_anual_ultimos_12m": ult_anio.to_dict(),
        "correlacion_con_colima": corr.to_dict(),
        "volatilidad": vol.to_dict(),
        "periodo_ultimos_12m": f"{(cr.index.max() - pd.DateOffset(months=11)).date()} a {cr.index.max().date()}",
    }


# ---------------------------------------------------------------- figuras
def _estilo(ax):
    for lado in ("top", "right"):
        ax.spines[lado].set_visible(False)
    for lado in ("left", "bottom"):
        ax.spines[lado].set_color(REJILLA)
    ax.tick_params(colors=TINTA2, labelsize=9)
    ax.grid(axis="y", color=REJILLA, linewidth=0.8)
    ax.set_axisbelow(True)


def figuras(serie, pron, est, e, anova) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "Liberation Sans", "font.size": 10, "text.color": TINTA,
                         "axes.labelcolor": TINTA2})
    IMG.mkdir(parents=True, exist_ok=True)

    # 1. Serie y pronóstico
    fig, ax = plt.subplots(figsize=(8, 3.6), dpi=200)
    s = serie.dropna().loc["2021-01-01":]
    f = pd.to_datetime(pron["fecha"])
    ax.fill_between(f, pron["limite_inferior_80"], pron["limite_superior_80"], color=COLOR["Colima"], alpha=0.18,
                    linewidth=0, label="Intervalo del 80 %")
    ax.plot(s.index, s.values, color=COLOR["Colima"], linewidth=2, label="Observado (EMEC)")
    ax.plot([s.index[-1], *f], [s.iloc[-1], *pron["pronostico"]], color=COLOR["Colima"], linewidth=2,
            linestyle=(0, (4, 2)), label="Pronóstico")
    ax.scatter(f, pron["pronostico"], s=22, color=COLOR["Colima"], edgecolor="white", linewidth=1.5, zorder=3)
    pico = pron.loc[pron["pronostico"].idxmax()]
    MES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
    fp = pd.Timestamp(pico["fecha"])
    ax.annotate(f"{MES[fp.month - 1]} {fp.year}: {pico['pronostico']:.1f}", (pd.Timestamp(pico["fecha"]), pico["pronostico"]),
                xytext=(-95, 8), textcoords="offset points", fontsize=9, color=TINTA)
    ax.set_ylabel("Índice de ingresos reales (2018 = 100)")
    ax.legend(frameon=False, fontsize=8.5, loc="lower right")
    _estilo(ax)
    fig.tight_layout()
    fig.savefig(IMG / "pronostico.png")
    plt.close(fig)

    # 2. Estacionalidad
    fig, ax = plt.subplots(figsize=(8, 3), dpi=200)
    meses = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
    ax.bar(meses, est.values - 100, bottom=100, color=[COLOR["Colima"] if v >= 100 else "#9ec5f0" for v in est.values],
           width=0.62, edgecolor="white", linewidth=2)
    ax.axhline(100, color=TINTA2, linewidth=0.8)
    for i, v in enumerate(est.values):
        if v == est.max() or v == est.min():
            ax.text(i, v + (1 if v > 100 else -1), f"{v:.0f}", ha="center", va="bottom" if v > 100 else "top", fontsize=9)
    ax.set_ylim(86, 130)
    ax.set_ylabel("Mes promedio = 100")
    _estilo(ax)
    fig.tight_layout()
    fig.savefig(IMG / "estacionalidad.png")
    plt.close(fig)

    # 3. Crecimiento anual por entidad (media móvil de 12 meses para leer tendencia)
    fig, ax = plt.subplots(figsize=(8, 3.6), dpi=200)
    cr = e.pivot_table(index="fecha", columns="entidad", values="ingresos_crec_anual").loc["2016-01-01":]
    for ent in ["Jalisco", "Michoacán", "Nayarit", "Colima"]:
        v = cr[ent].rolling(12).mean()
        ax.plot(v.index, v.values, color=COLOR[ent], linewidth=2.4 if ent == "Colima" else 1.6, label=ent)
    ax.axhline(0, color=TINTA2, linewidth=0.8)
    ax.set_ylabel("Crecimiento anual, % (media móvil 12 m)")
    ax.legend(frameon=False, fontsize=8.5, ncol=4, loc="upper left")
    _estilo(ax)
    fig.tight_layout()
    fig.savefig(IMG / "comparacion_regional.png")
    plt.close(fig)

    # 4. Diseño factorial: medias por celda
    c = pd.DataFrame(anova["celdas"])
    fig, ax = plt.subplots(figsize=(6, 3), dpi=200)
    for nivel, color in (("baja", "#9ec5f0"), ("alta", COLOR["Colima"])):
        sub = c[c["tiie_nivel"] == nivel].set_index("temporada").reindex(["baja", "alta"])
        x = np.arange(2) + (-0.18 if nivel == "baja" else 0.18)
        ax.bar(x, sub["mean"], width=0.34, color=color, edgecolor="white", linewidth=2, label=f"TIIE {nivel}")
        for xi, v, n in zip(x, sub["mean"], sub["size"]):
            ax.text(xi, v + (0.15 if v >= 0 else -0.15), f"{v:.1f} %\n(n={n})", ha="center",
                    va="bottom" if v >= 0 else "top", fontsize=8)
    ax.set_xticks([0, 1], ["Temporada baja", "Temporada alta"])
    ax.axhline(0, color=TINTA2, linewidth=0.8)
    ax.set_ylabel("Crecimiento anual promedio, %")
    ax.legend(frameon=False, fontsize=8.5)
    _estilo(ax)
    fig.tight_layout()
    fig.savefig(IMG / "factorial.png")
    plt.close(fig)


# ---------------------------------------------------------------- principal
def main() -> dict:
    SALIDA.mkdir(parents=True, exist_ok=True)
    serie = serie_estatal("colima")
    bt = backtest(serie)
    res_bt = resumen_backtest(bt)
    elegido = res_bt.index[0]
    pron = pronostico_final(serie, bt, elegido)
    est = factores_estacionales(serie)
    p, e = panel_colima(), panel_entidades()
    anova = anova_factorial(p)
    reg = regresion_factores(p)
    reg_ = comparacion_regional(e)

    bt.to_csv(SALIDA / "backtest.csv", index=False)
    pron.round(3).to_csv(SALIDA / "pronostico.csv", index=False)
    por_h = (bt[bt["modelo"] == elegido].assign(ape=lambda d: (d["real"] - d["pronostico"]).abs() / d["real"] * 100)
             .groupby("horizonte")["ape"].mean().round(2))
    resultados = {
        "serie": {"desde": str(serie.dropna().index.min().date()), "hasta": str(serie.dropna().index.max().date()),
                  "meses": int(serie.dropna().size)},
        "backtest": {"origenes": int(bt["origen"].nunique()), "desde": str(bt["origen"].min()),
                     "hasta": str(bt["origen"].max()),
                     "modelos": res_bt.round(2).reset_index().to_dict("records"),
                     "modelo_elegido": elegido, "mape_por_horizonte": por_h.to_dict()},
        "pronostico": pron.round(2).assign(fecha=lambda d: d["fecha"].astype(str)).to_dict("records"),
        "estacionalidad": est.round(1).to_dict(),
        "anova_factorial": anova,
        "regresion_factores": reg,
        "comparacion_regional": reg_,
    }
    (SALIDA / "resultados.json").write_text(json.dumps(resultados, ensure_ascii=False, indent=2, default=str),
                                            encoding="utf-8")
    figuras(serie, pron, est, e, anova)
    return resultados


if __name__ == "__main__":
    r = main()
    print(json.dumps({k: r[k] for k in ("backtest", "pronostico")}, ensure_ascii=False, indent=1, default=str))
