"""Traduce los resultados estadísticos a frases que entiende la dueña del negocio.

Regla: cada número va acompañado de qué significa y de qué se puede hacer con él.
Los términos técnicos (MAPE, valor p, intervalo del 80 %) solo aparecen en el «detalle técnico».
No depende de Streamlit, así que se puede probar con unittest.
"""
from __future__ import annotations

import math

import pandas as pd

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre"]
MESES_CORTOS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
MOTIVO_MES = {"ago": "regreso a clases", "dic": "posadas, fiestas y aguinaldo", "may": "Día de las Madres",
              "nov": "El Buen Fin y graduaciones", "ene": "la cuesta de enero", "feb": "después de las fiestas"}

GLOSARIO = {
    "Ticket promedio": "Lo que deja en promedio cada cita atendida (sin propina).",
    "Ocupación": "De cada 100 horas que tus sillas estuvieron disponibles, cuántas se usaron. 100 = siempre llenas.",
    "Citas que no llegan": "Citas agendadas en las que la persona no se presentó ni avisó.",
    "Rango probable": "Entre qué cantidades caerá lo más seguro el resultado; 8 de cada 10 veces queda dentro.",
    "Quincena": "Días 14, 15 y 16 y los dos primeros y dos últimos de cada mes, cuando la gente cobra.",
    "Pesos reales": "Pesos ajustados por la inflación: sirven para comparar con años anteriores de forma justa.",
    "Competencia": "Salones y peluquerías registrados por el INEGI (DENUE) cerca de tu local.",
}


def dinero(x: float) -> str:
    return f"${x:,.0f}"


def mes_largo(fecha) -> str:
    f = pd.Timestamp(fecha)
    return f"{MESES[f.month - 1]} de {f.year}"


def de_cada(pct: float, base: int = 100) -> str:
    """6.4 → «6 de cada 100»; 70 → «7 de cada 10»."""
    if base == 10:
        return f"{round(pct / 10):.0f} de cada 10"
    return f"{round(pct):.0f} de cada 100"


def mas_menos(pct: float) -> str:
    return f"{abs(pct):.0f} % {'más' if pct >= 0 else 'menos'}"


def confiable(p: float | None) -> str:
    if p is None or (isinstance(p, float) and math.isnan(p)):
        return ""
    if p < 0.05:
        return "Esto se comprobó con tus datos: no es casualidad."
    return "Con los datos que hay todavía no se puede asegurar; podría ser casualidad."


# ------------------------------------------------------------------ resumen
def resumen(k: dict, a: dict) -> str:
    u = a["ultimos_12_meses"]
    txt = (f"En los últimos 12 meses atendiste **{u['citas']:,} citas** (unas {u['citas_por_dia']:.0f} por día abierto) "
           f"y cobraste **{dinero(u['ingresos'])}**")
    if k.get("ingresos_12m_cambio") is not None:
        txt += f", {mas_menos(k['ingresos_12m_cambio'])} que el año anterior"
    txt += (f". En {mes_largo(k['mes'])} cada cita dejó en promedio **{dinero(k['ticket_ultimo'])}** y se usaron "
            f"**{k['ocupacion_ultimo']:.0f} de cada 100** horas de silla disponibles.")
    pr = a["pronostico"]["ingresos"][0]
    txt += f" Para {mes_largo(pr['mes'])} se esperan alrededor de **{dinero(pr['pronostico'])}**."
    return txt


KPI_AYUDA = {
    "ingresos": "Todo lo cobrado por servicios en los últimos 12 meses completos, sin propinas. "
                "La flecha compara con los 12 meses anteriores.",
    "citas": "Citas que sí se atendieron. No cuenta canceladas ni las que no llegaron.",
    "ticket": "Lo que deja en promedio cada cita. Si sube, cada clienta te deja más dinero (por precio o por "
              "servicios más caros). La flecha compara con el mismo mes del año pasado.",
    "ocupacion": "De cada 100 horas que tus sillas estuvieron abiertas, cuántas se usaron. Arriba de 80 ya casi no "
                 "cabe nadie más; abajo de 50 hay mucho tiempo libre. La flecha está en puntos, contra el mismo mes "
                 "del año pasado.",
}


# ------------------------------------------------------------------ pronóstico
def pronostico(pr: list[dict], validacion: dict, var: str) -> dict:
    p = pr[0]
    error = validacion["mape_por_modelo"][validacion["modelo_elegido"]]
    if var == "ingresos":
        uno, rango = dinero, (lambda a, b: f"{dinero(a)} y {dinero(b)}")
    else:
        uno, rango = (lambda v: f"{v:,.0f} citas"), (lambda a, b: f"{a:,.0f} y {b:,.0f} citas")
    lectura = f"Para **{mes_largo(p['mes'])}** se esperan alrededor de **{uno(p['pronostico'])}**"
    if p.get("cambio_anual_pct") is not None and not pd.isna(p["cambio_anual_pct"]):
        lectura += f", {mas_menos(p['cambio_anual_pct'])} que el mismo mes del año pasado"
    lectura += f". Lo más probable es que quede entre **{rango(p['minimo_80'], p['maximo_80'])}**."
    ejemplo = 100_000 if var == "ingresos" else 500
    confianza = (f"¿Qué tan confiable es? Probamos el programa con meses que ya pasaron y se equivocó en promedio "
                 f"**{error:.0f} %**: si hubiera dicho {uno(ejemplo)}, lo real habría quedado más o menos entre "
                 f"{rango(ejemplo * (1 - error / 100), ejemplo * (1 + error / 100))}.")
    pico = max(pr, key=lambda x: x["pronostico"])
    bajo = min(pr, key=lambda x: x["pronostico"])
    accion = (f"El mes más fuerte de los próximos seis será **{mes_largo(pico['mes'])}** y el más flojo "
              f"**{mes_largo(bajo['mes'])}**. Compra producto y abre más espacios antes del mes fuerte; usa el flojo "
              "para promociones, capacitación o vacaciones del personal.")
    return {"lectura": lectura, "confianza": confianza, "accion": accion}


# ------------------------------------------------------------------ qué mueve las ventas
def temporada(t: dict) -> dict:
    alto = max(t, key=t.get)
    bajo = min(t, key=t.get)
    nombre = lambda m: MESES[MESES_CORTOS.index(m)]
    motivo = lambda m: f" ({MOTIVO_MES[m]})" if m in MOTIVO_MES else ""
    return {
        "lectura": (f"**{nombre(alto).capitalize()}** es tu mes más fuerte: llega {t[alto] - 100:.0f} % más trabajo que en un "
                    f"mes normal{motivo(alto)}. **{nombre(bajo).capitalize()}** es el más flojo: {100 - t[bajo]:.0f} % "
                    f"menos{motivo(bajo)}."),
        "accion": (f"Un mes antes de {nombre(alto)} surte tinte y producto y confirma que todo el personal esté "
                   f"disponible. En {nombre(bajo)} lanza promociones o paquetes para atraer clientas."),
        "como_leer": "Cada barra compara ese mes con un mes normal (la línea en 100). Arriba de la línea = más "
                     "trabajo de lo normal; abajo = menos.",
    }


def dias(d: dict) -> dict:
    alto = max(d, key=d.get)
    bajo = min(d, key=d.get)
    return {"lectura": f"El día con más citas es el **{alto.lower()}** (unas {d[alto]:.0f}) y el más tranquilo el "
                       f"**{bajo.lower()}** (unas {d[bajo]:.0f})."}


def quincena(q: dict) -> dict:
    sube = q["diferencia_pct"] >= 0
    lectura = (f"En días de quincena llegan **{mas_menos(q['diferencia_pct'])} clientes** que en días parecidos fuera "
               f"de quincena. {confiable(q['p_mann_whitney'])}")
    accion = ("Las promociones funcionan mejor fuera de quincena, cuando hay sillas libres; en quincena no hace falta "
              "descontar." if sube and q["p_mann_whitney"] < 0.05 else
              "La quincena no cambia mucho tu demanda: puedes programar promociones cualquier semana.")
    return {"lectura": lectura, "accion": accion}


def no_llegan(ns: dict) -> dict:
    peor = max(ns["por_canal_pct"], key=ns["por_canal_pct"].get)
    lectura = (f"De cada 100 citas agendadas, **{round(ns['tasa_12m_pct'])} no llegan**. En el último año fueron "
               f"{ns['no_show_12m']} citas: alrededor de **{dinero(ns['ingreso_perdido_estimado_12m'])}** que no "
               f"entraron. Faltan más las que se agendan por **{peor}** ({de_cada(ns['por_canal_pct'][peor])}).")
    p = ns.get("chi2_p")
    if p is not None:
        lectura += (" Esta diferencia entre canales se comprobó con tus datos." if p < 0.05 else
                    " Con los datos que hay, la diferencia entre canales podría ser casualidad.")
    accion = (f"Manda un mensaje de confirmación un día antes, sobre todo a las citas de {peor}. En servicios de más "
              "de una hora (tinte, mechas, keratina) pide un anticipo.")
    return {"lectura": lectura, "accion": accion}


def precio_real(pr: dict) -> dict | None:
    cambio = pr.get("ticket_real_cambio_anual_pct")
    if cambio is None:
        return None
    if cambio >= 0:
        lectura = (f"Quitando el efecto de la inflación, cada cita te deja **{cambio:.1f} % más** que hace un año: "
                   "tus precios le van ganando a la subida general de precios.")
        accion = "Mantén tus aumentos al menos al ritmo de la inflación (el INEGI la publica cada mes)."
    else:
        lectura = (f"Quitando el efecto de la inflación, cada cita te deja **{abs(cambio):.1f} % menos** que hace un "
                   "año: aunque cobres lo mismo, ese dinero ya alcanza para menos.")
        accion = "Revisa tu lista de precios: sube al menos lo que subió la inflación en el año."
    return {"lectura": lectura, "accion": accion}


def clientes(cl: dict) -> dict:
    dias_ = cl["dias_entre_visitas_mediana"]
    lectura = (f"**{de_cada(cl['pct_clientes_que_regresan'], 10)} clientes regresan.** La mitad vuelve en "
               f"{dias_:.0f} días o menos (unas {dias_ / 7:.0f} semanas).")
    accion = (f"Cuando alguien lleve más de {dias_:.0f} días sin venir, mándale un mensaje o una promoción para que "
              "regrese.")
    if cl["pct_citas_sin_cliente_id"] > 30:
        accion += (f" Hoy {cl['pct_citas_sin_cliente_id']:.0f} de cada 100 citas no tienen código de cliente: "
                   "anótalo siempre para saber quién regresa.")
    return {"lectura": lectura, "accion": accion}


def competencia(c: dict) -> dict | None:
    if not c.get("disponible"):
        return None
    a5, a10 = c["anillos"]["500m"], c["anillos"]["1000m"]
    lectura = (f"A menos de 500 metros (unas 5 cuadras) hay **{a5['establecimientos']} salones y peluquerías**, y a "
               f"menos de 1 km hay **{a10['establecimientos']}**. El más cercano está a unos "
               f"{c['competidor_mas_cercano_m']:.0f} m. {a5['altas_ultimos_24m']} de los cercanos abrieron en los "
               "últimos dos años.")
    accion = ("Con tanta competencia cerca, compite por especialidad, puntualidad y trato, no solo por precio. "
              "Revisa qué servicios no ofrecen los de tu cuadra.")
    return {"lectura": lectura, "accion": accion}


def ocupacion_como_leer() -> str:
    return ("Cada cuadro es una hora de un día de la semana. El número dice de cada 100 sillas disponibles cuántas "
            "estuvieron ocupadas en promedio el último año. Rosa más intenso = más lleno.")


def personal_como_leer(sillas: int) -> str:
    return (f"Cuántas personas conviene tener trabajando en cada hora el próximo mes, según las citas esperadas, "
            f"con un poco de holgura para que nadie espere (máximo {sillas}, una por silla). Compáralo con tu "
            "horario actual: donde tienes más gente que la sugerida puedes acomodar descansos; donde tienes menos, "
            "refuerza.")
