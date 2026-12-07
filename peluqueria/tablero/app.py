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

MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
# Paleta pastel: rosa, lavanda y menta sobre fondo crema rosado; texto ciruela para que se lea bien
ROSA, ROSA_FUERTE, LAVANDA, MENTA, CIRUELA, TEXTO, BORDE = (
    "#E8A0BF", "#C9679A", "#C3B1E1", "#A8DCC8", "#9C4F86", "#5B4A5E", "#F3D6E3")
FUENTE, FUENTE_TITULOS = "Quicksand", "Cormorant Garamond"

ESTILO = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Quicksand:wght@300;400;500&family=Cormorant+Garamond:ital,wght@0,400;0,500;0,600;1,400&display=swap');
.stApp {{ background: linear-gradient(180deg, #FFF9FB 0%, #FBF4FD 100%); }}
.stApp, .stMarkdown p, .stMarkdown li, label, [data-testid="stCaptionContainer"], [data-testid="stMetricLabel"] p,
.stTabs button p, .stRadio p, .stAlert p, .stDownloadButton button p {{
  font-family: '{FUENTE}', sans-serif !important; font-weight: 300 !important; color: {TEXTO};
}}
.stMarkdown strong {{ font-weight: 500 !important; }}
h1, h2, h3, [data-testid="stHeading"] * {{
  font-family: '{FUENTE_TITULOS}', serif !important; font-weight: 500 !important; color: {CIRUELA} !important;
  letter-spacing: 0.3px;
}}
h1 {{ font-size: 3rem !important; }}
[data-testid="stMetric"] {{
  background: #FFFFFF; border: 1px solid {BORDE}; border-radius: 22px; padding: 16px 20px;
  box-shadow: 0 4px 14px rgba(201, 103, 154, 0.08);
}}
[data-testid="stMetricValue"] {{ font-family: '{FUENTE}', sans-serif !important; font-weight: 400 !important;
  color: {TEXTO}; }}
[data-testid="stSidebar"] {{ background: linear-gradient(180deg, #FBEAF2 0%, #EEE7FA 100%); }}
.stTabs [data-baseweb="tab-list"] {{ gap: 6px; }}
.stTabs [data-baseweb="tab"] {{ background: #FFFFFF; border-radius: 999px; padding: 6px 18px;
  border: 1px solid {BORDE}; }}
.stTabs [aria-selected="true"] {{ background: #FBEAF2; border-color: {ROSA}; }}
.stTabs [aria-selected="true"] p {{ color: {CIRUELA} !important; font-weight: 500 !important; }}
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] {{ display: none; }}
.stDownloadButton button {{ border-radius: 999px; border: 1px solid {ROSA}; background: #FFFFFF; }}
[data-testid="stAlert"] {{ border-radius: 18px; }}
</style>
"""


def estilo_grafica(chart):
    """Mismas letras finas y colores suaves en todas las gráficas."""
    return (chart.configure(font=FUENTE, background="transparent")
            .configure_view(strokeWidth=0)
            .configure_axis(labelFont=FUENTE, titleFont=FUENTE, labelColor=TEXTO, titleColor=TEXTO,
                            labelFontWeight=300, titleFontWeight=400, gridColor="#F6E4EC", domainColor=BORDE,
                            tickColor=BORDE)
            .configure_legend(labelFont=FUENTE, titleFont=FUENTE, labelColor=TEXTO, titleColor=TEXTO,
                              labelFontWeight=300))

st.set_page_config(page_title=f"Tablero · {datos.NEGOCIO['nombre']}", page_icon="🌸", layout="wide")
d = datos.cargar()

st.markdown(ESTILO, unsafe_allow_html=True)
st.title(f"🌸 {datos.NEGOCIO['nombre']}")
st.caption("Observatorio del negocio: tus citas + datos públicos de INEGI (DENUE) y Banco de México (INPC).")

with st.sidebar:
    st.header("Tus datos")
    st.write("1. Exporta tus citas (o llena la plantilla en Excel y guárdala como CSV).\n"
             "2. Ponlas en `peluqueria/data/bronce/citas/`.\n"
             "3. Corre `python -m peluqueria.src.pipeline` y `python -m peluqueria.src.analisis`, "
             "o sube el archivo a GitHub y el workflow lo hace solo.")
    st.download_button("Descargar plantilla CSV", datos.plantilla(), "citas_plantilla.csv", "text/csv")
    st.caption("Nunca guardes nombres ni teléfonos de clientes: usa un identificador como C-0001.")

if not d.listo:
    st.warning("Aún no hay datos procesados. Corre: `python -m peluqueria.src.generar_ejemplo`, "
               "`python -m peluqueria.src.pipeline` y `python -m peluqueria.src.analisis`.")
    st.stop()

a = d.analisis
if a.get("datos_de_ejemplo"):
    st.info("Estás viendo **datos de ejemplo** (ficticios). Cambia los archivos `ejemplo_*.csv` por las "
            "exportaciones reales de la peluquería para ver tus números.", icon="ℹ️")

k = datos.kpis(d.mensual)
mes_txt = f"{MESES[k['mes'].month - 1]} {k['mes'].year}"
fmt = lambda v, suf=" %": None if v is None else f"{v:+.1f}{suf}"
c1, c2, c3, c4 = st.columns(4)
c1.metric("Ingresos, últimos 12 meses", f"${k['ingresos_12m']:,.0f}", fmt(k["ingresos_12m_cambio"]))
c2.metric("Citas atendidas, últimos 12 meses", f"{k['citas_12m']:,}", fmt(k["citas_12m_cambio"]))
c3.metric(f"Ticket promedio ({mes_txt})", f"${k['ticket_ultimo']:,.0f}", fmt(k["ticket_cambio"]))
c4.metric(f"Sillas ocupadas ({mes_txt})", f"{k['ocupacion_ultimo']:.0f} %", fmt(k["ocupacion_cambio_pp"], " pp"))

t_rec, t_pron, t_agenda, t_serv, t_comp, t_cal = st.tabs(
    ["Recomendaciones", "Pronóstico", "Agenda y personal", "Servicios y clientes", "Competencia", "Calidad de datos"])

with t_rec:
    st.subheader("Qué hacer este mes")
    for i, r in enumerate(a["recomendaciones"], 1):
        st.markdown(f"**{i}.** {r}")

with t_pron:
    var = st.radio("Variable", ["ingresos", "citas"], horizontal=True,
                   format_func=lambda v: "Ingresos ($)" if v == "ingresos" else "Citas atendidas")
    col = "ingresos" if var == "ingresos" else "citas_atendidas"
    hist = d.mensual[d.mensual["mes_completo"]][["mes", col]].rename(columns={col: "valor"}).assign(tipo="Registrado")
    pr = d.pronostico[d.pronostico["variable"] == var]
    fut = pd.concat([hist.tail(1), pr[["mes", "pronostico"]].rename(columns={"pronostico": "valor"})]).assign(tipo="Pronóstico")
    banda = alt.Chart(pr).mark_area(opacity=0.45, color=LAVANDA).encode(
        x="mes:T", y=alt.Y("minimo_80:Q", title=None), y2="maximo_80:Q",
        tooltip=[alt.Tooltip("mes:T", format="%b %Y", title="Mes"),
                 alt.Tooltip("minimo_80:Q", format=",.0f", title="Mínimo probable"),
                 alt.Tooltip("maximo_80:Q", format=",.0f", title="Máximo probable")])
    linea = alt.Chart(pd.concat([hist, fut])).mark_line(strokeWidth=2.5, color=ROSA_FUERTE, point=alt.OverlayMarkDef(size=28, filled=True, color=ROSA_FUERTE)).encode(
        x=alt.X("mes:T", title=None), y=alt.Y("valor:Q", title="Ingresos ($)" if var == "ingresos" else "Citas"),
        strokeDash=alt.StrokeDash("tipo:N", legend=alt.Legend(title=None, orient="top")),
        tooltip=[alt.Tooltip("mes:T", format="%b %Y", title="Mes"), alt.Tooltip("valor:Q", format=",.0f", title="Valor"),
                 "tipo:N"])
    st.altair_chart(estilo_grafica((banda + linea).properties(height=340)), use_container_width=True, theme=None)
    v = a["validacion"][var]
    st.caption(f"Modelo: {v['modelo_elegido']}. Error medio en la validación: "
               f"{v['mape_por_modelo'][v['modelo_elegido']]:.1f} % ({v['origenes']} meses de prueba, 1 a 6 meses adelante).")
    tabla = pr.assign(Mes=pr["mes"].map(lambda f: f"{MESES[f.month - 1]} {f.year}"))[
        ["Mes", "pronostico", "minimo_80", "maximo_80", "mismo_mes_anio_anterior", "cambio_anual_pct"]]
    tabla.columns = ["Mes", "Pronóstico", "Mínimo probable", "Máximo probable", "Mismo mes año anterior", "Cambio anual %"]
    st.dataframe(tabla, hide_index=True, use_container_width=True)

with t_agenda:
    st.subheader("¿Cuándo se llena?")
    dh = d.dia_hora.assign(Día=lambda x: x["dia"], Hora=lambda x: x["hora"].map(lambda h: f"{h:02d}:00"))
    calor = alt.Chart(dh).mark_rect(stroke="#FFF9FB", strokeWidth=3, cornerRadius=6).encode(
        x=alt.X("Hora:O", title=None), y=alt.Y("Día:O", sort=DIAS, title=None),
        color=alt.Color("ocupacion_pct:Q", scale=alt.Scale(domain=[0, 50, 100], range=["#FFF4F8", ROSA, CIRUELA]), title="% sillas ocupadas"),
        tooltip=["Día", "Hora", alt.Tooltip("ocupacion_pct:Q", format=".0f", title="% ocupado"),
                 alt.Tooltip("citas_que_inician:Q", format=".1f", title="Citas que empiezan")])
    st.altair_chart(estilo_grafica(calor.properties(height=260)), use_container_width=True, theme=None)
    st.caption("Promedio de los últimos 12 meses. Rosa más intenso = más sillas ocupadas.")
    pm = a["proximo_mes"]
    f = pd.Timestamp(pm["mes"])
    st.subheader(f"Personal recomendado para {MESES[f.month - 1]} {f.year}")
    tab = d.personal.pivot(index="dia_semana", columns="hora", values="personal_recomendado")
    tab.index = [DIAS[i] for i in tab.index]
    tab.columns = [f"{h:02d}:00" for h in tab.columns]
    st.dataframe(tab.astype("Int64"), use_container_width=True)
    st.caption(f"Se esperan {pm['citas_por_dia_esperadas']} citas por día abierto. Personas = sillas ocupadas "
               f"esperadas + 15 % de holgura (redondeado), hasta {datos.NEGOCIO['sillas']}.")

with t_serv:
    s12 = d.servicios[d.servicios["mes"] > d.servicios["mes"].max() - pd.DateOffset(months=12)]
    g = s12.groupby("servicio", as_index=False)[["ingresos", "citas"]].sum().sort_values("ingresos", ascending=False)
    c1, c2 = st.columns([3, 2])
    c1.subheader("Ingresos por servicio (12 meses)")
    c1.altair_chart(estilo_grafica(alt.Chart(g).mark_bar(color=ROSA, cornerRadiusEnd=10, height=18).encode(
        x=alt.X("ingresos:Q", title="Ingresos ($)"), y=alt.Y("servicio:N", sort="-x", title=None),
        tooltip=["servicio", alt.Tooltip("ingresos:Q", format="$,.0f"), alt.Tooltip("citas:Q", format=",")])
        .properties(height=320)), use_container_width=True, theme=None)
    ns = a["no_show"]
    c2.subheader("Citas que no llegaron")
    c2.metric("Tasa (12 meses)", f"{ns['tasa_12m_pct']:.1f} %", help="De las citas agendadas, cuántas no llegaron")
    c2.metric("Ingreso perdido estimado", f"${ns['ingreso_perdido_estimado_12m']:,.0f}")
    c2.dataframe(pd.Series(ns["por_canal_pct"], name="% no llegó").rename_axis("Canal").reset_index(),
                 hide_index=True, use_container_width=True)
    cl = a["clientes"]
    st.subheader("Clientes")
    x1, x2, x3 = st.columns(3)
    x1.metric("Clientes identificados", f"{int(cl['clientes_identificados']):,}")
    x2.metric("Regresan al menos una vez", f"{cl['pct_clientes_que_regresan']:.0f} %")
    x3.metric("Días entre visitas (mediana)", f"{cl['dias_entre_visitas_mediana']:.0f}")
    st.caption(f"{cl['pct_citas_sin_cliente_id']:.0f} % de las citas no tienen identificador de cliente: "
               "regístralo para medir mejor la recurrencia.")

with t_comp:
    comp = a.get("competencia", {})
    if not comp.get("disponible"):
        st.info("Aún no hay captura del DENUE. Se hace sola en GitHub Actions con el secret DENUE_TOKEN, o local con "
                "`python -m peluqueria.src.denue` y la variable DENUE_TOKEN.")
    else:
        an = comp["anillos"]
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Salones y peluquerías a menos de 500 m", an["500m"]["establecimientos"])
        c2.metric("A menos de 1 km", an["1000m"]["establecimientos"])
        c3.metric(f"En {comp['municipio_del_negocio']}", f"{comp['establecimientos_municipio']:,}")
        c4.metric("En todo Colima", f"{comp['establecimientos_estado']:,}")
        u = datos.NEGOCIO["ubicacion"]
        capas = [pdk.Layer("ColumnLayer", d.celdas, get_position="[clon, clat]", get_elevation="establecimientos",
                           elevation_scale=40, radius=230, get_fill_color=[232, 160, 191, 200], pickable=True),
                 pdk.Layer("ScatterplotLayer", pd.DataFrame([{"lat": u["lat"], "lon": u["lon"]}]),
                           get_position="[lon, lat]", get_radius=120, get_fill_color=[156, 79, 134, 240])]
        st.pydeck_chart(pdk.Deck(layers=capas, initial_view_state=pdk.ViewState(latitude=u["lat"], longitude=u["lon"],
                                                                                zoom=12.5, pitch=40),
                                 tooltip={"text": "{establecimientos} establecimientos en esta celda (~550 m)"},
                                 map_style=None))
        st.caption("Morado: tu negocio. Columnas: salones por celda de ~550 m (se ocultan celdas con menos de 3). "
                   "Fuente: INEGI, DENUE, SCIAN 812110.")
        mm = d.municipios.rename(columns={"nombre": "Municipio", "establecimientos": "Establecimientos",
                                          "micro_pct": "% micronegocios", "altas_ultimos_24m": "Abrieron en 24 meses",
                                          "conteo_oficial_cuantificar": "Conteo oficial INEGI"})
        st.dataframe(mm[["Municipio", "Establecimientos", "% micronegocios", "Abrieron en 24 meses",
                         "Conteo oficial INEGI"]], hide_index=True, use_container_width=True)

with t_cal:
    pq = d.pipeline["puerta_de_calidad"]
    c1, c2, c3 = st.columns(3)
    c1.metric("Citas evaluadas", f"{pq['citas_evaluadas']:,}")
    c2.metric("Aprobadas", f"{100 * pq['tasa_aprobacion']:.2f} %")
    c3.metric("En cuarentena", pq["citas_en_cuarentena"])
    it = d.pipeline["integracion"]
    st.caption(f"Duplicados por traslape de exportaciones eliminados: {it['duplicados_exactos_eliminados']:,}. "
               f"Correcciones de formato: {it['correcciones_de_formato']}.")
    if len(d.cuarentena):
        st.dataframe(d.cuarentena[["id_cita", "fecha_cruda", "hora_cruda", "servicio_crudo", "precio_crudo", "motivo",
                                   "archivo_bronce", "fila_bronce"]], hide_index=True, use_container_width=True)
        st.caption("Corrige estas citas en el archivo original y vuelve a correr el pipeline.")
