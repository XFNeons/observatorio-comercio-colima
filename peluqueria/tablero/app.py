"""Tablero de la peluquería: demanda, agenda, servicios, competencia y recomendaciones.

Desde la raíz del repo:
    pip install -r peluqueria/requirements.txt
    streamlit run peluqueria/tablero/app.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import altair as alt
import pandas as pd
import pydeck as pdk
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
import datos  # noqa: E402
import textos as tx  # noqa: E402

MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
# Diseño oscuro con acento rosa neón (referencia: tablero «Dashboard» oscuro).
# Los nombres de las constantes se conservan para no tocar el contenido de las pestañas.
ROSA, ROSA_FUERTE, LAVANDA, MENTA, CIRUELA, TEXTO, BORDE = (
    "#FF2DAA", "#FF2DAA", "#8B5CF6", "#FF7AC8", "#FFFFFF", "#E9E9EE", "#2E2E34")
FONDO, PANEL, TARJETA, TENUE = "#17171A", "#1F1F23", "#232328", "#8E8E99"
FUENTE, FUENTE_TITULOS = "Poppins", "Poppins"

ESTILO = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Poppins:wght@300;400;500;600;700&display=swap');
.stApp {{ background: {FONDO}; }}
[data-testid="stHeader"] {{ background: transparent; }}
.block-container {{ padding-top: 1.6rem; max-width: 1400px; }}
.stApp, .stMarkdown p, .stMarkdown li, label, [data-testid="stCaptionContainer"], [data-testid="stMetricLabel"] p,
.stTabs button p, .stRadio p, .stAlert p, .stDownloadButton button p, [data-testid="stExpander"] summary p {{
  font-family: '{FUENTE}', sans-serif !important; color: {TEXTO};
}}
.stMarkdown p, .stMarkdown li {{ font-weight: 300; }}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {{ color: {TENUE} !important; }}
.stMarkdown strong, .caja b {{ font-weight: 600 !important; color: #FFFFFF; }}
h1, h2, h3, [data-testid="stHeading"] * {{
  font-family: '{FUENTE}', sans-serif !important; font-weight: 600 !important; color: #FFFFFF !important;
  letter-spacing: 0.2px;
}}
h3 {{ font-size: 1.15rem !important; margin-top: 0.6rem; }}

/* barra superior */
.topbar {{ display: flex; justify-content: space-between; align-items: center; margin: 0 0 22px 0; }}
.topbar .mes {{ font-size: 1.7rem; font-weight: 600; color: #FFFFFF; }}
.topbar .sep {{ color: {TENUE}; margin: 0 18px; font-size: 1.2rem; }}
.topbar .seccion {{ color: {TENUE}; font-size: 1.15rem; font-weight: 400; letter-spacing: 0.5px; }}
.topbar .usuario {{ display: flex; align-items: center; gap: 14px; color: #FFFFFF; font-weight: 500; }}
.topbar .avatar {{ width: 38px; height: 38px; border-radius: 50%;
  background: radial-gradient(circle at 35% 35%, #FFFFFF 0 38%, {ROSA} 40% 100%);
  box-shadow: 0 0 18px rgba(255, 45, 170, 0.55); }}

/* tarjetas de cifras */
[data-testid="stMetric"] {{ background: {TARJETA}; border: 1px solid {BORDE}; border-radius: 16px;
  padding: 16px 20px; margin-bottom: 4px; }}
[data-testid="stMetricValue"], [data-testid="stMetricValue"] * {{ font-family: '{FUENTE}', sans-serif !important;
  font-weight: 500 !important; color: #FFFFFF !important; }}
[data-testid="stMetricLabel"] p {{ color: {TENUE} !important; font-size: 0.82rem !important; }}
[data-testid="stMetricDelta"], [data-testid="stMetricDelta"] div {{ color: {ROSA} !important; }}
[data-testid="stMetricDelta"] svg {{ fill: {ROSA} !important; color: {ROSA} !important; }}

/* barra lateral */
[data-testid="stSidebar"] {{ background: {PANEL}; border-right: 1px solid {BORDE}; }}
[data-testid="stSidebar"] h2, [data-testid="stSidebar"] h2 * {{ font-size: 0.95rem !important; color: #FFFFFF !important; }}
[data-testid="stExpander"] {{ background: {TARJETA}; border: 1px solid {BORDE} !important; border-radius: 12px; }}

/* pestañas como botones (Member · User types · User trends) */
.stTabs [data-baseweb="tab-list"] {{ gap: 10px; flex-wrap: wrap; }}
.stTabs [data-baseweb="tab"] {{ background: {TARJETA}; border-radius: 12px; padding: 12px 20px; height: auto;
  border: 1px solid {BORDE}; border-bottom: 3px solid transparent; }}
.stTabs [data-baseweb="tab"] p {{ font-weight: 600 !important; text-transform: uppercase; letter-spacing: 0.6px;
  font-size: 0.78rem !important; color: #D8D8DE !important; }}
.stTabs [aria-selected="true"] {{ border-bottom: 3px solid {ROSA}; box-shadow: 0 6px 18px -8px rgba(255, 45, 170, 0.7); }}
.stTabs [aria-selected="true"] p {{ color: #FFFFFF !important; }}
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] {{ display: none; }}

/* botones y avisos */
.stDownloadButton button {{ border-radius: 10px; border: 1px solid {ROSA}; background: transparent; color: #FFFFFF; }}
.stDownloadButton button:hover {{ background: rgba(255, 45, 170, 0.12); color: #FFFFFF; }}
[data-testid="stAlert"] {{ border-radius: 14px; background: {TARJETA}; border: 1px solid {BORDE}; }}

/* recuadros de texto */
.caja {{ background: {TARJETA}; border: 1px solid {BORDE}; border-radius: 16px; padding: 18px 22px;
  margin: 6px 0 14px 0; }}
.caja p {{ margin: 0 0 6px 0; color: {TEXTO}; font-weight: 300; line-height: 1.6; }}
.leer {{ border-left: 4px solid {LAVANDA}; }}
.hacer {{ border-left: 4px solid {ROSA}; box-shadow: inset 0 0 0 9999px rgba(255, 45, 170, 0.04); }}
.etiqueta {{ font-family: '{FUENTE}', sans-serif; font-size: 0.72rem; font-weight: 600; letter-spacing: 1.4px;
  text-transform: uppercase; color: {ROSA}; margin-bottom: 6px; }}
.leer .etiqueta {{ color: #B9A2FA; }}
.reco h4 {{ font-family: '{FUENTE}', sans-serif; font-size: 1.05rem; font-weight: 600; color: #FFFFFF;
  margin: 0 0 8px 0; }}
.reco {{ border-top: 3px solid {ROSA}; }}
.panel-titulo {{ font-size: 0.72rem; font-weight: 600; letter-spacing: 1.4px; text-transform: uppercase;
  color: {TENUE}; margin: 2px 0 6px 2px; }}
</style>
"""


def estilo_grafica(chart):
    """Gráficas oscuras: letras grises, líneas verticales tenues y sin bordes."""
    return (chart.configure(font=FUENTE, background="transparent")
            .configure_view(strokeWidth=0)
            .configure_axis(labelFont=FUENTE, titleFont=FUENTE, labelColor=TENUE, titleColor=TENUE,
                            labelFontWeight=400, titleFontWeight=400, gridColor="#2C2C32", domain=False,
                            tickColor="#2C2C32", labelPadding=8)
            .configure_axisY(grid=False)
            .configure_axisX(grid=True)
            .configure_legend(labelFont=FUENTE, titleFont=FUENTE, labelColor=TEXTO, titleColor=TENUE,
                              labelFontWeight=400))


def mapa_cilindros(celdas: pd.DataFrame, ubicacion: dict) -> pdk.Deck:
    """Mapa 3D: un cilindro por zona de ~5 cuadras; más alto y más rosa = más salones."""
    c = celdas.copy()
    t = (c["establecimientos"] - c["establecimientos"].min()) / max(1, c["establecimientos"].max() - c["establecimientos"].min())
    c["color"] = [[int(139 + (255 - 139) * v), int(92 + (45 - 92) * v), int(246 + (170 - 246) * v), 230] for v in t]
    local = pd.DataFrame([{"lat": ubicacion["lat"], "lon": ubicacion["lon"], "texto": "Tu local"}])
    capas = [
        pdk.Layer("ColumnLayer", c, get_position="[clon, clat]", get_elevation="establecimientos", elevation_scale=60,
                  radius=190, disk_resolution=32, extruded=True, coverage=0.9, get_fill_color="color",
                  pickable=True, auto_highlight=True),
        pdk.Layer("ScatterplotLayer", local, get_position="[lon, lat]", get_radius=110, stroked=True, filled=True,
                  get_fill_color=[255, 255, 255, 255], get_line_color=[255, 45, 170, 255], line_width_min_pixels=4),
        pdk.Layer("TextLayer", local, get_position="[lon, lat]", get_text="texto", get_size=16,
                  get_color=[255, 255, 255, 255], get_pixel_offset=[0, -26], font_family="Poppins, Arial",
                  font_weight=600),
    ]
    return pdk.Deck(layers=capas, map_provider="carto", height=460,
                    map_style="https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json",
                    initial_view_state=pdk.ViewState(latitude=ubicacion["lat"], longitude=ubicacion["lon"], zoom=12.8,
                                                     pitch=50, bearing=-18),
                    tooltip={"text": "{establecimientos} salones y peluquerías en esta zona"})


def linea_neon(datos_: pd.DataFrame, x: str, y: str, **enc):
    """Línea rosa con brillo (tres trazos superpuestos) y curva suave, como en la referencia."""
    base = alt.Chart(datos_).encode(x=x, y=y, **enc)
    brillo = [base.mark_line(color=ROSA, strokeWidth=w, opacity=o, interpolate="monotone")
              for w, o in ((14, 0.10), (8, 0.22))]
    return alt.layer(*brillo, base.mark_line(color=ROSA, strokeWidth=3, interpolate="monotone"))


st.set_page_config(page_title=f"{datos.NEGOCIO['nombre']}", page_icon="🌸", layout="wide")
d = datos.cargar()
st.markdown(ESTILO, unsafe_allow_html=True)


def md(t: str) -> str:
    """Negritas de Markdown (**x**) a HTML, para usarlas dentro de las cajas."""
    import re
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)


def caja(texto: str, tipo: str = "", etiqueta: str | None = None) -> None:
    eti = f'<div class="etiqueta">{etiqueta}</div>' if etiqueta else ""
    st.markdown(f'<div class="caja {tipo}">{eti}<p>{md(texto)}</p></div>', unsafe_allow_html=True)


def como_leer(texto: str) -> None:
    caja(texto, "leer", "Cómo leer esto")


def que_hacer(texto: str) -> None:
    caja(texto, "hacer", "Qué puedes hacer")



with st.sidebar:
    st.header("¿Qué significa…?")
    for termino, definicion in tx.GLOSARIO.items():
        with st.expander(termino):
            st.write(definicion)
    st.divider()
    st.header("Cargar tus citas")
    st.write("1. Llena la plantilla de Excel (una fila por servicio).\n"
             "2. Ponla en `peluqueria/data/bronce/citas/`.\n"
             "3. Corre el programa y vuelve a abrir esta página.")
    st.download_button("Descargar plantilla CSV", datos.plantilla(), "citas_plantilla.csv", "text/csv")
    st.caption("Nunca escribas nombres ni teléfonos de clientes: usa un código como C-0001.")

if not d.listo:
    st.warning("Todavía no hay datos procesados. Corre `python -m peluqueria.src.pipeline` y "
               "`python -m peluqueria.src.analisis` y vuelve a abrir esta página.")
    st.stop()

a = d.analisis
if a.get("datos_de_ejemplo"):
    st.info("Estás viendo **datos de ejemplo** (inventados). Cuando cargues las citas reales verás tus números.",
            icon="ℹ️")

# ------------------------------------------------------------------ barra superior, cifras clave y tendencia
k = datos.kpis(d.mensual)
mes_corto = f"{MESES[k['mes'].month - 1].capitalize()} {k['mes'].year}"
st.markdown(f'<div class="topbar"><div><span class="mes">{mes_corto}</span><span class="sep">|</span>'
            f'<span class="seccion">Tablero</span></div><div class="usuario">{datos.NEGOCIO["nombre"]}'
            f'<span class="avatar"></span></div></div>', unsafe_allow_html=True)

mes_txt = tx.mes_largo(k["mes"])
fmt = lambda v, suf=" %": None if v is None else f"{v:+.0f}{suf}"
col_cifras, col_principal = st.columns([1, 2.7], gap="medium")
c1 = c2 = c3 = c4 = col_cifras
c1.metric("Lo que cobraste en 12 meses", tx.dinero(k["ingresos_12m"]), fmt(k["ingresos_12m_cambio"]),
          help=tx.KPI_AYUDA["ingresos"])
c2.metric("Citas atendidas en 12 meses", f"{k['citas_12m']:,}", fmt(k["citas_12m_cambio"]), help=tx.KPI_AYUDA["citas"])
c3.metric(f"Lo que deja cada cita ({mes_txt})", tx.dinero(k["ticket_ultimo"]), fmt(k["ticket_cambio"]),
          help=tx.KPI_AYUDA["ticket"])
c4.metric(f"Qué tan lleno estuvo ({mes_txt})", f"{k['ocupacion_ultimo']:.0f} de 100",
          fmt(k["ocupacion_cambio_pp"], " pts"), help=tx.KPI_AYUDA["ocupacion"])
col_cifras.caption("Pasa el cursor sobre ⓘ para ver qué significa cada cifra. Las flechas comparan con el año anterior.")

with col_principal:
    caja(tx.resumen(k, a), etiqueta="Tu negocio en pocas palabras")
    st.markdown('<div class="panel-titulo">Lo que cobras al mes · lo que pasó y lo que esperamos</div>',
                unsafe_allow_html=True)
    hist_ = d.mensual[d.mensual["mes_completo"]][["mes", "ingresos"]].tail(18).rename(columns={"ingresos": "valor"})
    pr_ = d.pronostico[d.pronostico["variable"] == "ingresos"][["mes", "pronostico", "cambio_anual_pct"]]
    serie = pd.concat([hist_.assign(tipo="Lo que pasó"),
                       pr_.rename(columns={"pronostico": "valor"}).assign(tipo="Lo que esperamos")])
    serie["mes_txt"] = serie["mes"].map(tx.mes_largo)
    serie["etiqueta"] = serie["mes"].map(lambda f: MESES[f.month - 1].capitalize())
    orden = list(dict.fromkeys(serie["etiqueta"] + " " + serie["mes"].dt.strftime("%y")))
    serie["x"] = serie["etiqueta"] + " " + serie["mes"].dt.strftime("%y")
    xenc = alt.X("x:N", sort=orden, title=None, axis=alt.Axis(labelAngle=0, labelExpr="split(datum.label, ' ')[0]"))
    yenc = alt.Y("valor:Q", title=None, axis=alt.Axis(format="$,.0s"), scale=alt.Scale(zero=False))
    zona = alt.Chart(serie[serie["tipo"] == "Lo que esperamos"]).mark_rect(color="#FFFFFF", opacity=0.04).encode(x=xenc)
    tip = [alt.Tooltip("mes_txt:N", title="Mes"), alt.Tooltip("valor:Q", format="$,.0f", title="Pesos"),
           alt.Tooltip("tipo:N", title="")]
    siguiente = serie[serie["tipo"] == "Lo que esperamos"].head(1).assign(
        badge=lambda x: x["cambio_anual_pct"].map(lambda v: f"{v:+.0f}%"))
    punto = alt.Chart(siguiente).mark_point(shape="circle", size=110, filled=True, color=FONDO, stroke="#FFFFFF",
                                            strokeWidth=2.5).encode(x=xenc, y=yenc)
    badge = alt.Chart(siguiente).mark_text(dy=-24, fontWeight=600, fontSize=12, color="#FFFFFF").encode(
        x=xenc, y=yenc, text="badge:N")
    caja_badge = alt.Chart(siguiente).mark_point(shape="square", size=1300, filled=True, color=ROSA, opacity=1,
                                                 yOffset=-24).encode(x=xenc, y=yenc)
    sel = alt.Chart(serie).mark_point(opacity=0, size=400).encode(x=xenc, y=yenc, tooltip=tip)
    principal = alt.layer(zona, linea_neon(serie, xenc, yenc), punto, caja_badge, badge, sel).properties(height=300)
    st.altair_chart(estilo_grafica(principal), use_container_width=True, theme=None)
    st.caption("La zona sombreada son los próximos meses (lo que esperamos). La etiqueta rosa compara el próximo "
               "mes con el mismo mes del año pasado.")

comp_ = a.get("competencia", {})
if comp_.get("disponible") and len(d.celdas):
    st.markdown("### Salones y peluquerías alrededor de tu local")
    st.pydeck_chart(mapa_cilindros(d.celdas, datos.NEGOCIO["ubicacion"]), use_container_width=True)
    como_leer("El punto blanco es tu local. Cada cilindro es una zona de unas 5 cuadras: entre más alto y más rosa, "
              "más salones hay ahí. Puedes girar el mapa con clic derecho y acercarte con la rueda del ratón. Las "
              "zonas con menos de 3 salones no se muestran, para cuidar la privacidad. Fuente: INEGI, DENUE.")

t_rec, t_pron, t_agenda, t_mueve, t_serv, t_comp, t_cal = st.tabs(
    ["✅ Qué hacer", "📈 Cuánto vas a vender", "🕒 Cuándo se llena", "🌷 Qué mueve tus ventas",
     "💇 Servicios y clientes", "📍 Competencia", "🔎 Revisión de datos"])

# ------------------------------------------------------------------ qué hacer
with t_rec:
    st.subheader("Lo que te recomendamos este mes")
    st.caption("Salen de tus propios datos. Cada una dice por qué y qué puedes hacer.")
    for r in a["recomendaciones"]:
        if isinstance(r, str):                          # análisis anterior al formato nuevo
            caja(r)
            continue
        st.markdown(f'<div class="caja reco"><h4>{r["titulo"]}</h4><p><b>Por qué:</b> {md(r["por_que"])}</p>'
                    f'<p><b>Qué hacer:</b> {md(r["que_hacer"])}</p></div>', unsafe_allow_html=True)

# ------------------------------------------------------------------ pronóstico
with t_pron:
    var = st.radio("¿Qué quieres ver?", ["ingresos", "citas"], horizontal=True,
                   format_func=lambda v: "Dinero que vas a cobrar" if v == "ingresos" else "Número de citas")
    pr = d.pronostico[d.pronostico["variable"] == var].assign(mes_txt=lambda x: x["mes"].map(tx.mes_largo))
    texto = tx.pronostico(pr.assign(mes=pr["mes"].astype(str)).to_dict("records"), a["validacion"][var], var)
    caja(texto["lectura"])
    col = "ingresos" if var == "ingresos" else "citas_atendidas"
    hist = (d.mensual[d.mensual["mes_completo"]][["mes", col]].rename(columns={col: "valor"})
            .assign(tipo="Lo que pasó", mes_txt=lambda x: x["mes"].map(tx.mes_largo)))
    fut = pd.concat([hist.tail(1), pr[["mes", "mes_txt", "pronostico"]].rename(columns={"pronostico": "valor"})]).assign(
        tipo="Lo que esperamos")
    titulo_y = "Pesos al mes" if var == "ingresos" else "Citas al mes"
    banda = alt.Chart(pr).mark_area(opacity=0.28, color=LAVANDA).encode(
        x="mes:T", y=alt.Y("minimo_80:Q", title=None), y2="maximo_80:Q",
        tooltip=[alt.Tooltip("mes_txt:N", title="Mes"),
                 alt.Tooltip("minimo_80:Q", format=",.0f", title="Por lo menos"),
                 alt.Tooltip("maximo_80:Q", format=",.0f", title="Cuando mucho")])
    linea = alt.Chart(pd.concat([hist, fut])).mark_line(
        strokeWidth=2.5, color=ROSA_FUERTE, point=alt.OverlayMarkDef(size=28, filled=True, color=ROSA_FUERTE)).encode(
        x=alt.X("mes:T", title=None), y=alt.Y("valor:Q", title=titulo_y),
        strokeDash=alt.StrokeDash("tipo:N", legend=alt.Legend(title=None, orient="top")),
        tooltip=[alt.Tooltip("mes_txt:N", title="Mes"), alt.Tooltip("valor:Q", format=",.0f", title="Valor"),
                 alt.Tooltip("tipo:N", title="")])
    st.altair_chart(estilo_grafica((banda + linea).properties(height=340)), use_container_width=True, theme=None)
    como_leer("La línea continua es lo que ya pasó, mes por mes. La punteada es lo que esperamos para los próximos "
              "seis meses. La franja lila es el rango probable: lo más seguro es que el resultado real quede dentro.")
    caja(texto["confianza"])
    que_hacer(texto["accion"])
    tabla = pr.assign(Mes=pr["mes"].map(tx.mes_largo))
    fm = tx.dinero if var == "ingresos" else (lambda v: f"{v:,.0f}")
    tabla = pd.DataFrame({
        "Mes": tabla["Mes"], "Lo esperado": tabla["pronostico"].map(fm),
        "Por lo menos": tabla["minimo_80"].map(fm), "Cuando mucho": tabla["maximo_80"].map(fm),
        "Mismo mes del año pasado": tabla["mismo_mes_anio_anterior"].map(lambda v: "" if pd.isna(v) else fm(v)),
        "Cambio": tabla["cambio_anual_pct"].map(lambda v: "" if pd.isna(v) else tx.mas_menos(v)),
    })
    st.dataframe(tabla, hide_index=True, use_container_width=True)
    with st.expander("Detalle técnico (para el equipo y el profesor)"):
        v = a["validacion"][var]
        st.write(f"Modelo elegido: **{v['modelo_elegido']}**, por menor error porcentual absoluto medio (MAPE) en una "
                 f"validación con origen móvil: {v['origenes']} meses de prueba × 6 horizontes. El rango probable es el "
                 "intervalo empírico del 80 % (percentiles 10 y 90 de los errores de esa validación).")
        st.dataframe(pd.Series(v["mape_por_modelo"], name="MAPE (%)").rename_axis("Modelo").reset_index(),
                     hide_index=True)

# ------------------------------------------------------------------ agenda
with t_agenda:
    st.subheader("¿A qué horas se llena el local?")
    dh = d.dia_hora.assign(Día=lambda x: x["dia"], Hora=lambda x: x["hora"].map(lambda h: f"{h:02d}:00"),
                           Ocupadas=lambda x: x["ocupacion_pct"].round(0))
    base = alt.Chart(dh).encode(x=alt.X("Hora:O", title=None), y=alt.Y("Día:O", sort=DIAS, title=None))
    calor = base.mark_rect(stroke=FONDO, strokeWidth=3, cornerRadius=6).encode(
        color=alt.Color("ocupacion_pct:Q", scale=alt.Scale(domain=[0, 50, 100], range=["#26262C", "#8E1F63", ROSA]),
                        legend=alt.Legend(title="De cada 100 sillas, ocupadas")),
        tooltip=["Día", "Hora", alt.Tooltip("Ocupadas:Q", format=".0f", title="De cada 100 sillas, ocupadas"),
                 alt.Tooltip("citas_que_inician:Q", format=".1f", title="Citas que empiezan a esta hora")])
    numeros = base.mark_text(font=FUENTE, fontSize=11).encode(
        text=alt.Text("Ocupadas:Q", format=".0f"),
        color=alt.value("#FFFFFF"))
    st.altair_chart(estilo_grafica((calor + numeros).properties(height=270)), use_container_width=True, theme=None)
    como_leer(tx.ocupacion_como_leer())
    pm = a["proximo_mes"]
    st.subheader(f"¿Cuántas personas poner en {tx.mes_largo(pm['mes'])}?")
    tab = d.personal.pivot(index="dia_semana", columns="hora", values="personal_recomendado")
    tab.index = [DIAS[i] for i in tab.index]
    tab.columns = [f"{h:02d}:00" for h in tab.columns]
    st.dataframe(tab.astype("Int64"), use_container_width=True)
    como_leer(tx.personal_como_leer(datos.NEGOCIO["sillas"]) +
              f" Para ese mes se esperan unas {pm['citas_por_dia_esperadas']:.0f} citas por día abierto.")

# ------------------------------------------------------------------ qué mueve las ventas
with t_mueve:
    st.subheader("Temporadas del año")
    t = tx.temporada(a["temporada"])
    caja(t["lectura"])
    est = pd.DataFrame({"Mes": list(a["temporada"]), "Índice": list(a["temporada"].values())})
    est["Mes"] = est["Mes"].map(lambda m: tx.MESES[tx.MESES_CORTOS.index(m)].capitalize())
    est["Diferencia"] = est["Índice"] - 100
    est["Lectura"] = est["Diferencia"].map(lambda v: f"{abs(v):.0f} % {'más' if v >= 0 else 'menos'} que un mes normal")
    barras = alt.Chart(est).mark_bar(cornerRadius=8, size=26).encode(
        x=alt.X("Mes:N", sort=list(est["Mes"]), title=None, axis=alt.Axis(labelAngle=0)),
        y=alt.Y("Diferencia:Q", title="% más o menos que un mes normal"),
        color=alt.condition("datum.Diferencia >= 0", alt.value(ROSA), alt.value(LAVANDA)),
        tooltip=["Mes", alt.Tooltip("Lectura:N", title="")])
    cero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color=TENUE, strokeWidth=1).encode(y="y:Q")
    st.altair_chart(estilo_grafica((barras + cero).properties(height=260)), use_container_width=True, theme=None)
    como_leer("Cada barra compara ese mes con un mes normal (la línea en cero). Rosa hacia arriba = más trabajo de "
              "lo normal; lila hacia abajo = menos.")
    que_hacer(t["accion"])

    st.subheader("Días de la semana")
    caja(tx.dias(a["dia_semana_citas_prom"])["lectura"])

    st.subheader("La quincena")
    q = tx.quincena(a["quincena"])
    caja(q["lectura"])
    que_hacer(q["accion"])

    pr_real = tx.precio_real(a["precios"])
    if pr_real:
        st.subheader("Tus precios contra la inflación")
        caja(pr_real["lectura"])
        que_hacer(pr_real["accion"])

    with st.expander("Detalle técnico (para el equipo y el profesor)"):
        qd = a["quincena"]
        st.write(f"Quincena: comparación de citas diarias contra el promedio del mismo día de la semana en el mismo "
                 f"mes; prueba de Mann-Whitney, p = {qd['p_mann_whitney']:.2g} ({qd['dias_quincena']} días de quincena "
                 f"vs. {qd['dias_resto']}). Estacionalidad: citas por día abierto relativas al promedio de cada año. "
                 "Precios reales: ticket promedio deflactado con el INPC general de Banxico.")

# ------------------------------------------------------------------ servicios y clientes
with t_serv:
    s12 = d.servicios[d.servicios["mes"] > d.servicios["mes"].max() - pd.DateOffset(months=12)]
    g = s12.groupby("servicio", as_index=False)[["ingresos", "citas"]].sum().sort_values("ingresos", ascending=False)
    g["parte"] = 100 * g["ingresos"] / g["ingresos"].sum()
    top = g.iloc[0]
    st.subheader("¿Qué servicio te deja más dinero?")
    caja(f"**{top['servicio']}** te dejó {tx.dinero(top['ingresos'])} en el último año: "
         f"{tx.de_cada(top['parte'])} pesos que cobraste.")
    st.altair_chart(estilo_grafica(alt.Chart(g).mark_bar(color=ROSA, cornerRadiusEnd=10, height=18).encode(
        x=alt.X("ingresos:Q", title="Pesos cobrados en 12 meses"), y=alt.Y("servicio:N", sort="-x", title=None),
        tooltip=[alt.Tooltip("servicio:N", title="Servicio"), alt.Tooltip("ingresos:Q", format="$,.0f", title="Cobrado"),
                 alt.Tooltip("citas:Q", format=",", title="Citas")])
        .properties(height=320)), use_container_width=True, theme=None)
    que_hacer("Promociona más los servicios de arriba y revisa si los de abajo valen el tiempo que ocupan.")

    st.subheader("Citas que no llegan")
    n = tx.no_llegan(a["no_show"])
    caja(n["lectura"])
    que_hacer(n["accion"])

    st.subheader("¿Tus clientes regresan?")
    cl = tx.clientes(a["clientes"])
    caja(cl["lectura"])
    que_hacer(cl["accion"])

# ------------------------------------------------------------------ competencia
with t_comp:
    comp = tx.competencia(a.get("competencia", {}))
    if not comp:
        st.info("Todavía no hay datos de competencia. Se descargan del INEGI en GitHub Actions con el token del DENUE.")
    else:
        caja(comp["lectura"])
        c = a["competencia"]
        c1, c2, c3 = st.columns(3)
        c1.metric("A menos de 5 cuadras (500 m)", c["anillos"]["500m"]["establecimientos"])
        c2.metric("A menos de 1 km", c["anillos"]["1000m"]["establecimientos"])
        c3.metric(f"En todo {c['municipio_del_negocio']}", f"{c['establecimientos_municipio']:,}")
        st.caption("El mapa con los cilindros de competencia está arriba, debajo de la tendencia de ingresos.")
        que_hacer(comp["accion"])
        mm = d.municipios.rename(columns={"nombre": "Municipio", "establecimientos": "Salones y peluquerías",
                                          "altas_ultimos_24m": "Abrieron en los últimos 2 años"})
        st.dataframe(mm[["Municipio", "Salones y peluquerías", "Abrieron en los últimos 2 años"]], hide_index=True,
                     use_container_width=True)
        st.caption("Fuente: INEGI, Directorio Estadístico Nacional de Unidades Económicas (DENUE).")

# ------------------------------------------------------------------ revisión de datos
with t_cal:
    pq = d.pipeline["puerta_de_calidad"]
    st.subheader("¿Tus registros están bien capturados?")
    if pq["citas_en_cuarentena"] == 0:
        caja(f"Se revisaron **{pq['citas_evaluadas']:,} citas** y todas están bien capturadas.")
    else:
        caja(f"Se revisaron **{pq['citas_evaluadas']:,} citas**. **{pq['citas_en_cuarentena']}** tienen algún error y se "
             "apartaron para que no afecten los resultados. Abajo dice cuál es el problema y en qué archivo y fila están.")
        que_hacer("Corrige esas filas en tu Excel y vuelve a correr el programa; las citas corregidas entran solas.")
        if len(d.cuarentena):
            vista = d.cuarentena.rename(columns={"fecha_cruda": "Fecha escrita", "servicio_crudo": "Servicio escrito",
                                                 "precio_crudo": "Precio escrito", "motivo": "Qué está mal",
                                                 "archivo_bronce": "Archivo", "fila_bronce": "Fila"})
            st.dataframe(vista[["Archivo", "Fila", "Fecha escrita", "Servicio escrito", "Precio escrito", "Qué está mal"]],
                         hide_index=True, use_container_width=True)
    it = d.pipeline["integracion"]
    st.caption(f"Además se quitaron {it['duplicados_exactos_eliminados']:,} citas repetidas (aparecían en dos archivos) "
               "y se corrigió el formato de precios y fechas.")
