"""Tablero del Observatorio del Comercio al por Menor en Colima.

Desde la raíz del repo:
    pip install -r tablero/requirements.txt
    streamlit run tablero/app.py
"""
from __future__ import annotations

import altair as alt
import pandas as pd
import pydeck as pdk
import streamlit as st

import datos

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]
ORDEN_ESTADOS = ["Colima", "Jalisco", "Michoacán", "Nayarit"]


def mes_texto(f: pd.Timestamp) -> str:
    return f"{MESES[f.month - 1]} de {f.year}"


def pct(v: float) -> str:
    return f"{'+' if v > 0 else ''}{v:.1f} %"


st.set_page_config(page_title="Observatorio del Comercio al por Menor en Colima", page_icon="🛒", layout="wide")


@st.cache_data(show_spinner=False)
def cargar_cache(_marca: float) -> datos.Datos:
    return datos.cargar()


def marca_archivos() -> float:
    """Cambia cuando el pipeline reescribe Oro, para recargar el caché."""
    rutas = [p for base in (datos.E1, datos.E2) for p in base.glob("data*/oro/*") if p.is_file()]
    return max((p.stat().st_mtime for p in rutas), default=0.0)


d = cargar_cache(marca_archivos())

# ------------------------------------------------------------------ barra lateral
with st.sidebar:
    st.header("Datos")
    if d.modo == "real":
        st.success("Datos reales de la capa Oro.")
    elif d.modo == "demostración":
        st.warning("Datos **sintéticos** del modo demostración. No son cifras de INEGI ni de Banxico.")
    else:
        st.error("Todavía no hay tablas de Oro.")
    for etiqueta, carpeta in [("E1", d.carpeta_e1), ("E2", d.carpeta_e2)]:
        if carpeta is not None:
            st.caption(f"{etiqueta}: `{carpeta.relative_to(datos.RAIZ).as_posix()}`")
    if st.button("Generar datos de demostración", help="Corre E1 y E2 con --demo (tarda menos de un minuto)"):
        with st.spinner("Corriendo los pipelines en modo demostración..."):
            errores = datos.generar_demo()
        st.cache_data.clear()
        if errores:
            st.error("\n".join(errores))
        st.rerun()
    st.divider()
    st.caption("Fuentes: INEGI (EMEC, INPC, DENUE) y Banco de México (SIE). "
               "Este tablero no representa una postura oficial de esas instituciones.")

# ------------------------------------------------------------------ encabezado
st.title("Observatorio del Comercio al por Menor en Colima")
st.caption("Capa Oro del pipeline: series mensuales (E1) y estructura espacial del comercio (E2)")

if d.modo == "sin datos":
    st.info("No hay datos para mostrar. Corre el workflow de GitHub Actions o usa el botón "
            "**Generar datos de demostración** de la barra lateral.")
    st.stop()

u = datos.ultimo_mes(d.panel)
if u is not None:
    if u["crec"] is None:
        frase = "sin dato del año anterior para comparar"
    else:
        frase = f"{abs(u['crec']):.1f} % {'más' if u['crec'] >= 0 else 'menos'} que en el mismo mes del año anterior"
    st.markdown(f"#### En {mes_texto(u['fecha'])}, el índice de ingresos del comercio al por menor de Colima "
                f"fue de **{u['indice']:.1f}** puntos, {frase}.")

# ------------------------------------------------------------------ indicadores
puerta = d.reporte.get("puerta_de_calidad", {})
c1, c2, c3, c4 = st.columns(4)
if u is not None:
    c1.metric("Índice de ingresos, Colima (2018 = 100)", f"{u['indice']:.1f}",
              None if u["crec"] is None else f"{pct(u['crec'])} anual")
if puerta:
    c2.metric("Aprobación de la Puerta de Calidad", f"{100 * puerta.get('tasa_aprobacion', 0):.1f} %",
              help=f"{puerta.get('registros_evaluados', 0):,} registros evaluados en la última corrida")
    c3.metric("Registros en cuarentena", f"{puerta.get('registros_en_cuarentena', 0):,}",
              help="Ninguno se borra: cada uno conserva su motivo")
if not d.municipios.empty:
    c4.metric("Establecimientos del sector 46 (DENUE)", f"{int(d.municipios['establecimientos'].sum()):,}",
              help="Suma de los 10 municipios de Colima, después de la Puerta de Calidad")

tab_series, tab_espacial, tab_calidad = st.tabs(["Ingresos y factores", "Comercio por municipio", "Calidad de datos"])

# ------------------------------------------------------------------ pestaña 1
with tab_series:
    if not d.entidades.empty:
        st.subheader("Índice de ingresos del comercio al por menor por estado")
        st.caption("EMEC, índice 2018 = 100. La caída de 2020 es el cierre por COVID-19 y se conserva como dato real.")
        estados = [e for e in ORDEN_ESTADOS if e in set(d.entidades["entidad"])]
        elegidos = st.multiselect("Estados", estados, default=estados)
        serie = d.entidades[d.entidades["entidad"].isin(elegidos)].dropna(subset=["ingresos"])
        graf = (alt.Chart(serie).mark_line(point=False)
                .encode(x=alt.X("fecha:T", title=None),
                        y=alt.Y("ingresos:Q", title="Índice", scale=alt.Scale(zero=False)),
                        color=alt.Color("entidad:N", sort=ORDEN_ESTADOS, title=None),
                        tooltip=[alt.Tooltip("fecha:T", format="%Y-%m", title="Mes"), "entidad:N",
                                 alt.Tooltip("ingresos:Q", format=".1f", title="Índice"),
                                 alt.Tooltip("ingresos_crec_anual:Q", format="+.1f", title="Crecimiento anual %")])
                .properties(height=320).interactive(bind_y=False))
        st.altair_chart(graf, use_container_width=True)

    izq, der = st.columns(2)
    with izq:
        st.subheader("Crecimiento anual por temporada y TIIE")
        st.caption("Diseño 2×2 de la pregunta E2. Temporada alta: julio, agosto, noviembre y diciembre.")
        fac = datos.diseno_factorial(d.panel)
        if fac.empty:
            st.info("Faltan columnas de ingresos o TIIE en Oro.")
        else:
            st.dataframe(fac.rename(columns={"temporada": "Temporada", "tiie_nivel": "TIIE",
                                             "crec_promedio": "Crecimiento anual promedio (%)", "meses": "Meses"}),
                         hide_index=True, use_container_width=True)
    with der:
        st.subheader("Factores macroeconómicos")
        cols = [c for c in ["tiie", "inflacion_anual"] if c in d.panel]
        if cols:
            largo = d.panel.melt(id_vars="fecha", value_vars=cols, var_name="factor", value_name="valor").dropna()
            largo["factor"] = largo["factor"].map({"tiie": "TIIE 28 días (%)", "inflacion_anual": "Inflación anual (%)"})
            st.altair_chart(alt.Chart(largo).mark_line()
                            .encode(x=alt.X("fecha:T", title=None), y=alt.Y("valor:Q", title="%"),
                                    color=alt.Color("factor:N", title=None),
                                    tooltip=[alt.Tooltip("fecha:T", format="%Y-%m"), "factor:N",
                                             alt.Tooltip("valor:Q", format=".2f")])
                            .properties(height=260), use_container_width=True)

# ------------------------------------------------------------------ pestaña 2
with tab_espacial:
    if d.municipios.empty:
        st.info("Todavía no hay datos del DENUE en Oro.")
    else:
        izq, der = st.columns([3, 2])
        with izq:
            st.subheader("Densidad de establecimientos")
            if d.hexagonos:
                for f in d.hexagonos["features"]:
                    p = f["properties"]
                    p["texto"] = "suprimido (menos de 3)" if p.get("suprimido") else f"{int(p['establecimientos'])} establecimientos"
                maximo = max((f["properties"].get("por_km2") or 0) for f in d.hexagonos["features"]) or 1
                capa = pdk.Layer(
                    "GeoJsonLayer", d.hexagonos, pickable=True, stroked=False, filled=True, opacity=0.75,
                    get_fill_color=f"properties.suprimido ? [200,200,200,120] : "
                                   f"[255, 255 - 220 * properties.por_km2 / {maximo}, 60, 200]")
                st.pydeck_chart(pdk.Deck(layers=[capa], map_style="light",
                                         initial_view_state=pdk.ViewState(latitude=19.1, longitude=-103.95, zoom=8.3),
                                         tooltip={"text": "{hex_id}\n{texto}\n{por_km2} por km²"}))
                st.caption("Hexágonos de 1 km de lado. En gris, celdas suprimidas por privacidad.")
            else:
                st.info("El mapa de hexágonos se genera cuando GeoPandas está instalado (pipeline de E2).")
        with der:
            st.subheader("Por municipio")
            m = d.municipios.sort_values("establecimientos", ascending=False)
            st.altair_chart(alt.Chart(m).mark_bar()
                            .encode(x=alt.X("establecimientos:Q", title="Establecimientos"),
                                    y=alt.Y("municipio:N", sort="-x", title=None),
                                    tooltip=["municipio", "establecimientos",
                                             alt.Tooltip("pct_micro:Q", format=".1f", title="% micronegocios"),
                                             alt.Tooltip("dist_mediana_competidor_m:Q", format=",.0f",
                                                         title="Competidor más cercano (m, mediana)")])
                            .properties(height=320), use_container_width=True)
        cols = [c for c in ["municipio", "establecimientos", "pct_del_estado", "pct_micro", "pct_altas_recientes",
                            "dist_mediana_competidor_m", "establecimientos_por_km2", "diferencia_pct"] if c in m]
        st.dataframe(m[cols].rename(columns={
            "municipio": "Municipio", "establecimientos": "Establecimientos", "pct_del_estado": "% del estado",
            "pct_micro": "% micro (0-5 personas)", "pct_altas_recientes": "% altas recientes",
            "dist_mediana_competidor_m": "Competidor más cercano (m)", "establecimientos_por_km2": "Por km²",
            "diferencia_pct": "Diferencia vs. conteo oficial (%)"}), hide_index=True, use_container_width=True)
        if not d.comparativo.empty:
            st.subheader("Estructura por tamaño: Colima vs. estados vecinos")
            est = [c for c in d.comparativo.columns if c.startswith("pct_estrato_")]
            largo = d.comparativo.melt(id_vars="entidad", value_vars=est, var_name="estrato", value_name="pct")
            nombres = {"1": "0-5", "2": "6-10", "3": "11-30", "4": "31-50", "5": "51-100", "6": "101-250", "7": "251+"}
            largo["estrato"] = largo["estrato"].str[-1].map(nombres) + " personas"
            st.altair_chart(alt.Chart(largo).mark_bar()
                            .encode(x=alt.X("pct:Q", stack="normalize", title="% de establecimientos"),
                                    y=alt.Y("entidad:N", sort=ORDEN_ESTADOS, title=None),
                                    color=alt.Color("estrato:N", sort=list(nombres.values()), title="Estrato"),
                                    tooltip=["entidad", "estrato", alt.Tooltip("pct:Q", format=".1f")])
                            .properties(height=200), use_container_width=True)

# ------------------------------------------------------------------ pestaña 3
with tab_calidad:
    integ = d.reporte.get("integracion", {})
    linaje = d.reporte.get("linaje", {})
    a, b, c = st.columns(3)
    a.metric("Registros leídos de Bronce", f"{integ.get('registros_bronce', 0):,}")
    b.metric("Conflictos de revisión resueltos", f"{integ.get('conflictos_de_revision', 0):,}")
    c.metric("Filas de Oro sin linaje", f"{linaje.get('filas_oro_sin_linaje', 0):,}",
             help="Cada fila de Oro debe poder rastrearse hasta su archivo Bronce")
    st.subheader("Por qué se rechazaron registros")
    motivos = datos.motivos_cuarentena(d.cuarentena)
    if motivos.empty:
        st.success("La última corrida no mandó registros a cuarentena.")
    else:
        st.dataframe(motivos.rename(columns={"motivo": "Motivo", "registros": "Registros"}),
                     hide_index=True, use_container_width=True)
        with st.expander("Ver registros en cuarentena"):
            st.dataframe(d.cuarentena, hide_index=True, use_container_width=True)
    if d.reporte.get("faltantes"):
        st.subheader("Diagnóstico de faltantes")
        st.dataframe(pd.DataFrame(d.reporte["faltantes"]), hide_index=True, use_container_width=True)
