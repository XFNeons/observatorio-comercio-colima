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
.caja {{ background: #FFFFFF; border: 1px solid {BORDE}; border-radius: 20px; padding: 18px 22px;
  margin: 6px 0 14px 0; box-shadow: 0 4px 14px rgba(201, 103, 154, 0.06); }}
.caja p {{ margin: 0 0 6px 0; }}
.leer {{ background: #F6F1FC; border-left: 4px solid {LAVANDA}; }}
.hacer {{ background: #F0FAF6; border-left: 4px solid {MENTA}; }}
.etiqueta {{ font-family: '{FUENTE}', sans-serif; font-size: 0.78rem; font-weight: 500; letter-spacing: 1.2px;
  text-transform: uppercase; color: {CIRUELA}; margin-bottom: 4px; }}
.reco h4 {{ font-family: '{FUENTE_TITULOS}', serif; font-size: 1.45rem; font-weight: 600; color: {CIRUELA};
  margin: 0 0 6px 0; }}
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


st.title(f"🌸 {datos.NEGOCIO['nombre']}")
st.caption("Tus citas, explicadas en sencillo, más datos públicos de INEGI y Banco de México.")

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

# ------------------------------------------------------------------ resumen y cifras clave
k = datos.kpis(d.mensual)
caja(tx.resumen(k, a), etiqueta="Tu negocio en pocas palabras")

mes_txt = tx.mes_largo(k["mes"])
fmt = lambda v, suf=" %": None if v is None else f"{v:+.0f}{suf}"
c1, c2, c3, c4 = st.columns(4)
c1.metric("Lo que cobraste en 12 meses", tx.dinero(k["ingresos_12m"]), fmt(k["ingresos_12m_cambio"]),
          help=tx.KPI_AYUDA["ingresos"])
c2.metric("Citas atendidas en 12 meses", f"{k['citas_12m']:,}", fmt(k["citas_12m_cambio"]), help=tx.KPI_AYUDA["citas"])
c3.metric(f"Lo que deja cada cita ({mes_txt})", tx.dinero(k["ticket_ultimo"]), fmt(k["ticket_cambio"]),
          help=tx.KPI_AYUDA["ticket"])
c4.metric(f"Qué tan lleno estuvo ({mes_txt})", f"{k['ocupacion_ultimo']:.0f} de 100",
          fmt(k["ocupacion_cambio_pp"], " pts"), help=tx.KPI_AYUDA["ocupacion"])
st.caption("Pasa el cursor sobre el ícono ⓘ de cada cifra para ver qué significa. Las flechas comparan con el año anterior.")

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
    banda = alt.Chart(pr).mark_area(opacity=0.45, color=LAVANDA).encode(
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
    calor = base.mark_rect(stroke="#FFF9FB", strokeWidth=3, cornerRadius=6).encode(
        color=alt.Color("ocupacion_pct:Q", scale=alt.Scale(domain=[0, 50, 100], range=["#FFF4F8", ROSA, CIRUELA]),
                        legend=alt.Legend(title="De cada 100 sillas, ocupadas")),
        tooltip=["Día", "Hora", alt.Tooltip("Ocupadas:Q", format=".0f", title="De cada 100 sillas, ocupadas"),
                 alt.Tooltip("citas_que_inician:Q", format=".1f", title="Citas que empiezan a esta hora")])
    numeros = base.mark_text(font=FUENTE, fontSize=11).encode(
        text=alt.Text("Ocupadas:Q", format=".0f"),
        color=alt.condition("datum.ocupacion_pct > 60", alt.value("#FFFFFF"), alt.value(TEXTO)))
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
    cero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color=TEXTO, strokeWidth=1).encode(y="y:Q")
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
        u = datos.NEGOCIO["ubicacion"]
        capas = [pdk.Layer("ColumnLayer", d.celdas, get_position="[clon, clat]", get_elevation="establecimientos",
                           elevation_scale=40, radius=230, get_fill_color=[232, 160, 191, 200], pickable=True),
                 pdk.Layer("ScatterplotLayer", pd.DataFrame([{"lat": u["lat"], "lon": u["lon"]}]),
                           get_position="[lon, lat]", get_radius=120, get_fill_color=[156, 79, 134, 240])]
        st.pydeck_chart(pdk.Deck(layers=capas, initial_view_state=pdk.ViewState(latitude=u["lat"], longitude=u["lon"],
                                                                                zoom=12.5, pitch=40),
                                 tooltip={"text": "{establecimientos} salones en esta zona"}, map_style=None))
        como_leer("El punto morado es tu local. Cada columna rosa es una zona de unas 5 cuadras: entre más alta, más "
                  "salones hay ahí. Las zonas con menos de 3 salones no se muestran, para cuidar la privacidad.")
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
