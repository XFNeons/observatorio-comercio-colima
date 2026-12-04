"""Genera docs/reporte-final.pdf (reporte técnico ejecutivo de la entrega E4).

Formato del Tecnológico: carta, márgenes de 1.9 cm, Arial 12 justificado
(Liberation Sans, métricamente idéntica a Arial), títulos en negritas 14/12,
número de página abajo a la derecha, rótulos de tabla arriba y de figura abajo,
tabla de contenido, referencias IEEE y declarativa de uso de IA.

Uso (desde la raíz del repo):
    python E4/e4/src/analisis.py      # primero: cifras y figuras del análisis
    python E4/e4/src/reporte.py

Los datos del equipo, la fecha y la entrevista se editan en
E4/e4/docs/E4/reporte_config.json. Si existe E4/e4/docs/E4/portada.png
(portada con logos SEP/TecNM/ITC) se usa como portada.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether, NextPageTemplate, PageBreak,
                                PageTemplate, Paragraph, Spacer, Table, TableStyle)
from reportlab.platypus.tableofcontents import TableOfContents

RAIZ = Path(__file__).resolve().parents[3]
E4 = RAIZ / "E4" / "e4"
DOCS = E4 / "docs" / "E4"
IMG = DOCS / "img"
SALIDA = RAIZ / "docs" / "reporte-final.pdf"
REPO = "https://github.com/XFNeons/observatorio-comercio-colima"

# ------------------------------------------------------------------ fuentes y estilos
_LIB = Path("/usr/share/fonts/truetype/liberation")
for nombre, archivo in {"Arial": "LiberationSans-Regular.ttf", "Arial-Bold": "LiberationSans-Bold.ttf",
                        "Arial-Italic": "LiberationSans-Italic.ttf",
                        "Arial-BoldItalic": "LiberationSans-BoldItalic.ttf"}.items():
    pdfmetrics.registerFont(TTFont(nombre, str(_LIB / archivo)))
pdfmetrics.registerFontFamily("Arial", normal="Arial", bold="Arial-Bold", italic="Arial-Italic",
                              boldItalic="Arial-BoldItalic")

MARGEN = 1.9 * cm
ANCHO = letter[0] - 2 * MARGEN
AZUL = colors.HexColor("#1b4f8c")
GRIS = colors.HexColor("#666666")
FONDO = colors.HexColor("#eef3fa")

CUERPO = ParagraphStyle("cuerpo", fontName="Arial", fontSize=12, leading=14.5, alignment=TA_JUSTIFY, spaceAfter=8)
VINETA = ParagraphStyle("vineta", parent=CUERPO, leftIndent=16, bulletIndent=4, spaceAfter=4)
H1 = ParagraphStyle("h1", fontName="Arial-Bold", fontSize=14, leading=17, spaceBefore=6, spaceAfter=10,
                    textColor=colors.black, keepWithNext=True)
H2 = ParagraphStyle("h2", fontName="Arial-Bold", fontSize=12, leading=15, spaceBefore=8, spaceAfter=6,
                    keepWithNext=True)
ROTULO = ParagraphStyle("rotulo", fontName="Arial", fontSize=10, leading=12, alignment=TA_CENTER, spaceAfter=4,
                        spaceBefore=4, textColor=colors.black)
CELDA = ParagraphStyle("celda", fontName="Arial", fontSize=9.5, leading=11.5, alignment=TA_LEFT)
CELDA_B = ParagraphStyle("celda_b", parent=CELDA, fontName="Arial-Bold", textColor=colors.white)
CODIGO = ParagraphStyle("codigo", fontName="Courier", fontSize=9, leading=11, leftIndent=8, backColor=FONDO,
                        borderPadding=(4, 4, 4, 4), spaceBefore=4, spaceAfter=10)
REF = ParagraphStyle("ref", parent=CUERPO, fontSize=11, leading=13.5, leftIndent=26, firstLineIndent=-26,
                     alignment=TA_LEFT)
NOTA = ParagraphStyle("nota", parent=CUERPO, fontSize=10.5, leading=13, backColor=FONDO,
                      borderPadding=(6, 6, 6, 6), spaceBefore=4, spaceAfter=12)


# ------------------------------------------------------------------ documento con índice
class Documento(BaseDocTemplate):
    def __init__(self, ruta, **kw):
        super().__init__(str(ruta), pagesize=letter, leftMargin=MARGEN, rightMargin=MARGEN, topMargin=MARGEN,
                         bottomMargin=MARGEN, title="Reporte técnico final · Observatorio del Comercio al por Menor en Colima",
                         author="Equipo OCMC · Instituto Tecnológico de Colima", **kw)
        marco = Frame(MARGEN, MARGEN, ANCHO, letter[1] - 2 * MARGEN, id="normal", leftPadding=0, rightPadding=0,
                      topPadding=0, bottomPadding=0)
        self.addPageTemplates([PageTemplate("portada", [marco]),
                               PageTemplate("normal", [marco], onPage=self._pie)])

    def _pie(self, canvas, doc):
        canvas.saveState()
        canvas.setFont("Arial", 10)
        canvas.setFillColor(GRIS)
        canvas.drawRightString(letter[0] - MARGEN, MARGEN * 0.55, str(doc.page))
        canvas.drawString(MARGEN, MARGEN * 0.55, "Observatorio del Comercio al por Menor en Colima · Reporte final E4")
        canvas.restoreState()

    def afterFlowable(self, f):
        if isinstance(f, Paragraph) and f.style.name in ("h1", "h2"):
            nivel = 0 if f.style.name == "h1" else 1
            texto = f.getPlainText()
            clave = f"s{abs(hash(texto))}"
            self.canv.bookmarkPage(clave)
            self.canv.addOutlineEntry(texto, clave, level=nivel, closed=nivel > 0)
            self.notify("TOCEntry", (nivel, texto, self.page, clave))


# ------------------------------------------------------------------ contenido con numeración
class Contenido:
    """Arma el documento; las tablas y figuras se numeran solas y se citan con {T:clave} / {F:clave}."""

    def __init__(self):
        self.items: list = []
        self.num = {"T": {}, "F": {}}

    def h1(self, t):
        self.items.append(("h1", t))

    def h2(self, t):
        self.items.append(("h2", t))

    def p(self, t, estilo=CUERPO):
        self.items.append(("p", t, estilo))

    def vinetas(self, lista):
        for t in lista:
            self.items.append(("li", t))

    def nota(self, t):
        self.items.append(("p", t, NOTA))

    def codigo(self, t):
        self.items.append(("code", t))

    def salto(self):
        self.items.append(("pb",))

    def tabla(self, clave, rotulo, filas, anchos, alinear_der=()):
        self.num["T"][clave] = len(self.num["T"]) + 1
        self.items.append(("tabla", clave, rotulo, filas, anchos, alinear_der))

    def figura(self, clave, ruta, rotulo, ancho=ANCHO):
        if not Path(ruta).exists():
            return
        self.num["F"][clave] = len(self.num["F"]) + 1
        self.items.append(("fig", clave, ruta, rotulo, ancho))

    def _ref(self, t):
        return re.sub(r"\{([TF]):(\w+)\}",
                      lambda m: f"{'Tabla' if m[1] == 'T' else 'Figura'} {self.num[m[1]].get(m[2], '?')}", t)

    def story(self):
        out = []
        for it in self.items:
            k = it[0]
            if k == "h1":
                out.append(Paragraph(it[1], H1))
            elif k == "h2":
                out.append(Paragraph(it[1], H2))
            elif k == "p":
                out.append(Paragraph(self._ref(it[1]), it[2]))
            elif k == "li":
                out.append(Paragraph(self._ref(it[1]), VINETA, bulletText="•"))
            elif k == "code":
                out.append(Paragraph(escape(it[1]).replace("\n", "<br/>").replace("  ", "&nbsp;&nbsp;"), CODIGO))
            elif k == "pb":
                out.append(PageBreak())
            elif k == "tabla":
                _, clave, rotulo, filas, anchos, der = it
                n = self.num["T"][clave]
                datos = [[Paragraph(str(c), CELDA_B) for c in filas[0]]]
                datos += [[Paragraph(self._ref(str(c)), CELDA) for c in f] for f in filas[1:]]
                tot = sum(anchos)
                t = Table(datos, colWidths=[ANCHO * a / tot for a in anchos], repeatRows=1)
                estilo = [("BACKGROUND", (0, 0), (-1, 0), AZUL),
                          ("VALIGN", (0, 0), (-1, -1), "TOP"),
                          ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor("#c9d3e0")),
                          ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f6f8fb")]),
                          ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
                t.setStyle(TableStyle(estilo))
                cab = [out.pop()] if out and isinstance(out[-1], Paragraph) and out[-1].style.name in ("h1", "h2") else []
                if len(filas) < 14:
                    out.append(KeepTogether(cab + [Paragraph(f"<b>Tabla {n}.</b> {rotulo}", ROTULO), t]))
                else:
                    out.append(KeepTogether(cab + [Paragraph(f"<b>Tabla {n}.</b> {rotulo}", ROTULO)]))
                    out.append(t)
                out.append(Spacer(1, 10))
            elif k == "fig":
                _, clave, ruta, rotulo, ancho = it
                n = self.num["F"][clave]
                img = Image(str(ruta))
                esc = ancho / img.imageWidth
                img.drawWidth, img.drawHeight = ancho, img.imageHeight * esc
                if img.drawHeight > 15 * cm:
                    f = 15 * cm / img.drawHeight
                    img.drawWidth, img.drawHeight = img.drawWidth * f, img.drawHeight * f
                cab = [out.pop()] if out and isinstance(out[-1], Paragraph) and out[-1].style.name in ("h1", "h2") else []
                out.append(KeepTogether(cab + [img, Paragraph(f"<b>Figura {n}.</b> {rotulo}", ROTULO), Spacer(1, 8)]))
        return out


# ------------------------------------------------------------------ figura de arquitectura
def figura_arquitectura(ruta: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyBboxPatch

    plt.rcParams["font.family"] = "Liberation Sans"
    fig, ax = plt.subplots(figsize=(9, 4.6), dpi=220)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 46)
    ax.axis("off")

    def caja(x, y, w, h, titulo, texto, color):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2", fc=color, ec="#3d5a80",
                                    lw=1))
        ax.text(x + w / 2, y + h - 2.2, titulo, ha="center", va="top", fontsize=11.5, weight="bold", color="#191919")
        ax.text(x + w / 2, y + h - 6, texto, ha="center", va="top", fontsize=9.2, color="#333333", linespacing=1.35)

    def flecha(x1, y1, x2, y2):
        ax.annotate("", (x2, y2), (x1, y1), arrowprops=dict(arrowstyle="-|>", color="#3d5a80", lw=1.4))

    caja(1, 25, 17, 19, "Fuentes", "INEGI EMEC (API BIE-BISE)\nBanxico SIE (TIIE, FIX,\nINPC)\nINEGI DENUE (API)", "#f2f2f2")
    caja(22, 25, 16, 19, "Bronce", "JSON crudo inmutable\nmanifiesto con SHA-256\nrobots.txt y pausas\nminimización (DENUE)", "#f3e3cf")
    caja(42, 25, 16, 19, "Puerta de\nCalidad", "\nPandera (lazy)\ncuarentena con motivo\nreglas por fuente", "#fde2e2")
    caja(62, 25, 16, 19, "Plata", "tipado y llaves únicas\nrevisiones de INEGI\nfaltantes y atípicos", "#e5e7eb")
    caja(82, 25, 17, 19, "Oro", "panel mensual Colima\npanel 4 entidades\nhexágonos DENUE\nlinaje Oro→Bronce", "#fbf0c4")
    for x in (18.8, 38.8, 58.8, 78.8):
        flecha(x, 34.5, x + 2.6, 34.5)
    caja(52, 2, 22, 17, "Análisis E4", "pronóstico 6 meses\nANOVA y regresión\ncomparación regional", "#dbeafe")
    caja(77, 2, 22, 17, "Consumo", "tablero Streamlit\ndataset CC BY 4.0\n(Release + datasheet)", "#dcfce7")
    caja(1, 2, 47, 17, "Orquestación: GitHub Actions", "captura-bronce.yml · lunes 07:17 (Colima) y manual\n"
         "pruebas → extracción → E1 → E2 → linaje → E4 → commit\nbenchmark-e3.yml · publicar-dataset.yml · notebook-e1.yml",
         "#eef2ff")
    flecha(90.5, 24.6, 90.5, 19.6)
    flecha(86, 24.6, 66, 19.6)
    flecha(74.6, 10.5, 76.4, 10.5)
    fig.tight_layout()
    fig.savefig(ruta)
    plt.close(fig)


# ------------------------------------------------------------------ utilidades de formato
def pct(x, d=1):
    return f"{x:.{d}f} %".replace("-", "−")


def num(x, d=1):
    return f"{x:,.{d}f}"


MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre"]


def mes_anio(fecha: str) -> str:
    a, m = fecha[:4], int(fecha[5:7])
    return f"{MESES[m - 1]} {a}"


def valor_p(p: float) -> str:
    return "< 0.001" if p < 0.001 else f"{p:.3f}"


# ------------------------------------------------------------------ portada
def portada(cfg: dict) -> list:
    img = DOCS / cfg.get("portada_imagen", "portada.png")
    if img.exists():
        im = Image(str(img))
        f = min(ANCHO / im.imageWidth, (letter[1] - 2 * MARGEN) / im.imageHeight)
        im.drawWidth, im.drawHeight = im.imageWidth * f, im.imageHeight * f
        return [im, NextPageTemplate("normal"), PageBreak()]
    c = ParagraphStyle("c", fontName="Arial", fontSize=12, leading=16, alignment=TA_CENTER)
    cb = ParagraphStyle("cb", parent=c, fontName="Arial-Bold", fontSize=14, leading=18)
    t = ParagraphStyle("t", parent=c, fontName="Arial-Bold", fontSize=22, leading=28, textColor=AZUL)
    integrantes = "<br/>".join(f"{escape(i['nombre'])} · No. de control {escape(i.get('numero_control', ''))}"
                               for i in cfg["integrantes"])
    return [Spacer(1, 1.2 * cm), Paragraph(escape(cfg["institucion"]), cb), Spacer(1, 6),
            Paragraph(escape(cfg["carrera"]), c), Paragraph(escape(cfg["materia"]), c), Spacer(1, 4 * cm),
            Paragraph(escape(cfg["titulo"]), t), Spacer(1, 10), Paragraph(escape(cfg["subtitulo"]), cb),
            Spacer(1, 4 * cm), Paragraph("<b>Integrantes</b>", c), Paragraph(integrantes, c), Spacer(1, 1.2 * cm),
            Paragraph(f"Repositorio: {REPO}", c), Paragraph("Tag de entrega: <b>e4</b>", c), Spacer(1, 1.2 * cm),
            Paragraph(f"{escape(cfg['lugar'])}, {escape(cfg['fecha'])}", c), NextPageTemplate("normal"), PageBreak()]


# ------------------------------------------------------------------ cuerpo del reporte
def contenido(cfg: dict, r: dict) -> Contenido:
    C = Contenido()
    bt, pron, an, rg, cr = (r["backtest"], r["pronostico"], r["anova_factorial"], r["regresion_factores"],
                            r["comparacion_regional"])
    mod = {m["modelo"]: m for m in bt["modelos"]}
    eleg = mod[bt["modelo_elegido"]]
    base = mod["Ingenuo estacional (línea base)"]
    dic = next(p for p in pron if p["fecha"].endswith("-12-01"))
    crec_esp = pron[0]["crec_anual_esperado_pct"]
    co = rg["coeficientes"]
    est = r["estacionalidad"]
    celdas = {(c["temporada"], c["tiie_nivel"]): c for c in an["celdas"]}
    tiie_baja = (celdas[("alta", "baja")]["mean"] * celdas[("alta", "baja")]["size"] + celdas[("baja", "baja")]["mean"]
                 * celdas[("baja", "baja")]["size"]) / (celdas[("alta", "baja")]["size"] + celdas[("baja", "baja")]["size"])
    tiie_alta = (celdas[("alta", "alta")]["mean"] * celdas[("alta", "alta")]["size"] + celdas[("baja", "alta")]["mean"]
                 * celdas[("baja", "alta")]["size"]) / (celdas[("alta", "alta")]["size"] + celdas[("baja", "alta")]["size"])

    # ---------------- resumen ejecutivo
    C.h1("Resumen ejecutivo")
    C.p("El Observatorio del Comercio al por Menor en Colima (OCMC) es un pipeline de datos abierto y automatizado que "
        "cada semana descarga estadísticas oficiales del INEGI y del Banco de México, las valida, las integra y "
        "responde una pregunta concreta para comerciantes y autoridades locales: <i>¿cómo se comportarán los ingresos "
        "del comercio al por menor en Colima en los próximos seis meses, qué factores explican sus variaciones y en qué "
        "se diferencia Colima de sus estados vecinos?</i>")
    C.p("Hallazgos principales al corte del 2 de diciembre de 2026:")
    C.vinetas([
        f"<b>Pronóstico.</b> Se espera que el índice de ingresos reales (2018 = 100) cierre diciembre de 2026 en "
        f"<b>{dic['pronostico']:.1f}</b> (intervalo del 80 %: {dic['limite_inferior_80']:.1f} a "
        f"{dic['limite_superior_80']:.1f}), es decir, alrededor de <b>{pct(crec_esp)}</b> más que un año antes. "
        f"El modelo elegido se equivoca en promedio <b>{pct(eleg['MAPE'], 2)}</b> (MAPE) a seis meses, frente a "
        f"{pct(base['MAPE'], 2)} de la línea base: cumple la meta de E0 (MAPE &lt; 5 % y mejor que el ingenuo estacional).",
        f"<b>Temporada.</b> Diciembre vende {pct(est['12'] - 100, 0)} más que un mes promedio y febrero "
        f"{pct(100 - est['2'], 0)} menos. La temporada mueve el <i>nivel</i> de ventas, pero no su crecimiento anual.",
        f"<b>Tasas de interés.</b> Con la TIIE por encima de su mediana, el crecimiento anual promedio fue de "
        f"{pct(tiie_alta)}, contra {pct(tiie_baja)} con tasas bajas (ANOVA, p {valor_p(an['efectos']['tiie']['p'])}). "
        f"Cada punto adicional de TIIE se asocia con {abs(co['tiie']['beta']):.2f} puntos menos de crecimiento "
        f"(regresión con errores Newey-West, p = {co['tiie']['p']:.3f}).",
        f"<b>Región.</b> Colima creció {pct(cr['crec_anual_ultimos_12m']['Colima'])} anual en los últimos 12 meses, "
        f"ligeramente por encima de Jalisco, Michoacán y Nayarit, pero su crecimiento de largo plazo no es "
        f"estadísticamente distinto (Kruskal-Wallis, p = {cr['kruskal_wallis']['p']:.2f}); los cuatro estados se "
        f"mueven juntos (correlación de {min(cr['correlacion_con_colima'].values()):.2f} a "
        f"{max(cr['correlacion_con_colima'].values()):.2f}).",
        "<b>Calidad y trazabilidad.</b> 1,780 de 1,780 registros mensuales y 14,401 de 14,401 establecimientos pasaron "
        "la Puerta de Calidad; cada fila de Oro se rastrea hasta su archivo Bronce y su huella SHA-256.",
        "<b>Operación.</b> Todo corre en GitHub Actions sin costo de infraestructura; el dataset se publica con licencia "
        "CC BY 4.0 y un <i>datasheet</i>. Este reporte incluye el manual para que un tercero reproduzca y opere el "
        "observatorio (sección 10).",
    ])
    C.salto()

    # ---------------- 1. Introducción
    C.h1("1. Introducción")
    C.h2("1.1 Problema y cliente")
    C.p("El comercio al por menor es uno de los principales empleadores de Colima y depende mucho de la temporada "
        "(regreso a clases, El Buen Fin, diciembre) y del turismo de Manzanillo. El 89 % de los establecimientos del "
        "estado son micronegocios de 0 a 5 personas (sección 5), que suelen decidir compras, inventario y crédito por "
        "intuición. INEGI publica cada mes la Encuesta Mensual sobre Empresas Comerciales (EMEC) por entidad "
        "federativa [1], pero los datos llegan dispersos, con rezago y sin interpretación local.")
    C.p("El cliente potencial es la cámara de comercio local (CANACO SERVYTUR Colima), la Secretaría de Desarrollo "
        "Económico del estado y, a través de ellas, los comerciantes. El observatorio les entrega un pronóstico a seis "
        "meses, la lectura de qué factores mueven las ventas y un comparativo con los estados vecinos, todo con datos "
        "públicos y verificables.")
    C.h2("1.2 Preguntas analíticas")
    C.tabla("preguntas", "Preguntas analíticas definidas en E0 y dónde se responden.", [
        ["#", "Pregunta", "Método", "Sección"],
        ["E1", "¿Cuál será el índice de ingresos reales del comercio al por menor en Colima en los próximos 6 meses?",
         "Validación con origen móvil de 4 modelos; meta MAPE &lt; 5 % y mejor que el ingenuo estacional", "8.1"],
        ["E2", "¿Cambia el crecimiento anual según la temporada y el nivel de la TIIE, y hay interacción?",
         "Diseño factorial 2×2 con ANOVA de dos vías; regresión con errores Newey-West", "8.2"],
        ["E3", "¿El comercio de Colima se comporta distinto al de Jalisco, Michoacán y Nayarit?",
         "Comparación de crecimientos, Kruskal-Wallis, correlaciones y cambio contra 2019", "8.3"],
    ], [0.6, 4.2, 4, 1])
    C.h2("1.3 Alcance de las entregas")
    C.p("El proyecto se construyó en cinco entregas. La {T:entregas} resume qué aportó cada una; todas viven en el "
        f"mismo repositorio público ({REPO}) y se identifican con un tag de git.")
    C.tabla("entregas", "Entregas del proyecto integrador.", [
        ["Tag", "Entrega", "Resultado principal", "Carpeta"],
        ["e0", "Propuesta y capa Bronce", "Pregunta, fuentes, análisis ético y extractor automático con GitHub Actions", "E0/"],
        ["e1", "Plata, Oro y Puerta de Calidad", "Validación con Pandera, cuarentena, faltantes, atípicos, escalamiento e integración", "E1/e1/"],
        ["e2", "Fuente especializada, ética y linaje", "DENUE geoespacial con GeoPandas, etica-datos.md, linaje Oro→Bronce", "E2/e2/"],
        ["e3", "Optimización y dataset publicado", "Benchmark antes/después, dataset CC BY 4.0 con datasheet", "E3/e3/"],
        ["e4", "Cierre y Demo Day", "Respuestas analíticas, pitch, este reporte y manual de operación", "E4/e4/, docs/"],
    ], [0.6, 2.6, 5, 1.4])

    # ---------------- 2. Arquitectura
    C.h1("2. Arquitectura del observatorio")
    C.p("El observatorio sigue la arquitectura medallón [12]: los datos crudos se guardan sin modificar (Bronce), pasan "
        "por una Puerta de Calidad que separa lo inválido, se limpian y tipan (Plata) y se integran en tablas listas "
        "para el análisis (Oro). La {F:arquitectura} muestra el flujo completo y la {T:componentes} los módulos "
        "que lo implementan.")
    figura_arquitectura(IMG / "arquitectura.png")
    C.figura("arquitectura", IMG / "arquitectura.png", "Arquitectura del observatorio y flujo semanal en GitHub Actions.")
    C.tabla("componentes", "Componentes principales del repositorio.", [
        ["Capa", "Módulo", "Función"],
        ["Bronce", "E0/src/extractor_bronce.py", "Consulta INEGI y Banxico, revisa robots.txt, reintenta con espera "
         "exponencial y guarda el JSON crudo con su SHA-256 en un manifiesto"],
        ["Bronce", "E2/e2/src/extractor_denue.py", "Captura del DENUE por municipio y estrato; elimina nombre, teléfono, "
         "correo y domicilio antes de guardar"],
        ["Calidad", "E1/e1/src/calidad.py", "Esquema Pandera; validación perezosa y cuarentena con motivo"],
        ["Plata/Oro", "E1/e1/src/pipeline.py", "Integración, revisiones de INEGI, faltantes, atípicos, escalamiento, "
         "discretización y reducción; caché incremental"],
        ["Oro geo", "E2/e2/src/geo.py", "GeoPandas (EPSG:6372), hexágonos de 1 km, competencia con BallTree, mapas"],
        ["Linaje", "E1/e1/src/linaje.py", "Tablas de linaje y verificación de hashes Oro → Bronce"],
        ["Publicación", "E3/e3/src/publicar.py", "Paquete Frictionless, licencia, datasheet, SHA256SUMS y Release"],
        ["Análisis", "E4/e4/src/analisis.py", "Pronóstico, ANOVA, regresión y comparación regional"],
        ["Consumo", "tablero/app.py", "Tablero Streamlit sobre Oro"],
    ], [1.5, 3, 5.8])

    # ---------------- 3. Fuentes y Bronce
    C.h1("3. Fuentes de datos y captura ética (capa Bronce)")
    C.p("Todas las fuentes son oficiales, se consultan por API documentada (no se hace scraping de HTML) y se "
        "identifican con un User-Agent con correo de contacto. Los tokens se guardan como <i>secrets</i> de GitHub y "
        "nunca aparecen en el repositorio ni en los logs. La {T:fuentes} resume las series capturadas.")
    C.tabla("fuentes", "Fuentes y series capturadas en Bronce (corrida del 2 de diciembre de 2026).", [
        ["Fuente", "Serie", "Cobertura", "Uso"],
        ["INEGI EMEC [1], [2]", "Ingresos reales al por menor: Colima, Jalisco, Michoacán, Nayarit (índice 2018 = 100)",
         "2008-01 a 2026-09 (225 meses)", "Variable objetivo y comparación"],
        ["INEGI EMEC", "Personal ocupado y remuneraciones medias reales, Colima", "2008-01 a 2026-09", "Contexto laboral"],
        ["Banxico SIE [3]", "TIIE a 28 días, tipo de cambio FIX e INPC general (SP1)", "2015-01 a 2026-12",
         "Factores explicativos"],
        ["INEGI DENUE [4]", "Establecimientos SCIAN 46 en los 10 municipios", "Corte 2026", "Capa geoespacial"],
    ], [2, 4.4, 2.4, 2])
    C.p("Medidas éticas y legales aplicadas (detalle en <font face='Courier'>E2/e2/docs/etica-datos.md</font>):")
    C.vinetas([
        "Se descarga y evalúa robots.txt de cada sitio en cada corrida; el 2 de diciembre de 2026 las tres rutas "
        "resultaron PERMITIDAS y quedó constancia en el log.",
        "Pausa de 2 s entre peticiones, reintentos con espera exponencial y ejecución semanal: una carga mínima para los "
        "servidores públicos.",
        "Se respetan los Términos de Libre Uso del INEGI [5] y la salvedad de uso del SIE: se cita la fuente y no se "
        "presenta el trabajo como postura oficial.",
        "Minimización: del DENUE se quitan nombre, razón social, teléfono, correo, sitio web y domicilio antes de escribir "
        "Bronce; los mapas publicados suprimen hexágonos con menos de 3 establecimientos.",
    ])

    # ---------------- 4. Calidad, Plata y Oro
    C.h1("4. Puerta de Calidad, Plata y Oro")
    C.p("Cada registro leído de Bronce pasa por un esquema Pandera [6] con validación perezosa: se evalúan todas las "
        "reglas y cada registro que falla va a una cuarentena de solo anexado con el motivo, la regla y la corrida. "
        "Lo válido continúa a Plata. Si INEGI revisa una cifra preliminar, se conserva la versión más reciente y el "
        "conflicto queda registrado.")
    C.tabla("calidad", "Resultados de E1 con datos reales (corrida del 2 de diciembre de 2026).", [
        ["Métrica", "Valor"],
        ["Registros leídos de Bronce", "7,486 (9 series, 9 capturas)"],
        ["Registros evaluados por la Puerta de Calidad", "1,780"],
        ["Válidos → Plata", "1,780 (100 %)"],
        ["En cuarentena", "0; las pruebas con datos sintéticos ejercitan cada regla"],
        ["Faltantes", "Solo los 3 meses que INEGI aún no publica (rezago estructural, no se imputan)"],
        ["Atípicos", "8 picos aislados reemplazados · 19 conservados por COVID-19 · 45 marcados para revisión"],
        ["Escalamiento", "Min-Max y Z-score con parámetros guardados en parametros_escalado.json"],
        ["Variables en Oro", "Ingresos, personal y remuneraciones de Colima, INPC, TIIE y tipo de cambio (ningún par con |r| ≥ 0.95)"],
    ], [4, 6])
    C.p("Los faltantes se clasificaron como MCAR, MAR o MNAR [7] probando si la falta se asocia con el valor de otras "
        "series (Mann-Whitney) o con el mes del año (chi-cuadrada), y por su posición en la serie: los huecos al final "
        "son rezago de publicación y no se imputan. Los atípicos se detectaron con tres "
        "métodos complementarios (rango intercuartílico, Z robusta y Isolation Forest [8]); los meses de la pandemia "
        "se conservaron porque son hechos reales, no errores. El notebook "
        "<font face='Courier'>E1/e1/docs/E1/limpieza.ipynb</font> documenta cada decisión con los datos reales.")

    # ---------------- 5. DENUE
    C.h1("5. Fuente especializada: DENUE geoespacial")
    C.p("Para entender <i>dónde</i> está el comercio se integró el Directorio Estadístico Nacional de Unidades "
        "Económicas [4]. Se capturaron 14,401 establecimientos del sector 46 y el total coincide exactamente con el "
        "conteo oficial de la consulta Cuantificar en los 10 municipios. La {F:mapa} muestra la densidad por hexágono "
        "de 1 km² en la proyección EPSG:6372.")
    C.figura("mapa", RAIZ / "E2/e2/docs/E2/img/mapa_densidad_hexagonos.png",
             "Densidad de establecimientos de comercio al por menor por hexágono de 1 km (se suprimen celdas con menos de 3).",
             ancho=ANCHO * 0.82)
    C.vinetas([
        "Colima (3,698), Manzanillo (3,582), Tecomán (2,601) y Villa de Álvarez (2,366) concentran el 85 % del comercio.",
        "El 89.3 % son micronegocios (0 a 5 personas); en los municipios rurales la proporción llega a 94–95 %.",
        "La distancia mediana al competidor más cercano del mismo giro va de 37 m (Minatitlán) a 66 m (Comala).",
        "La celda más densa, en el centro de Tecomán, supera los 300 establecimientos por km².",
    ])

    # ---------------- 6. Linaje
    C.h1("6. Linaje y trazabilidad")
    C.p("Cada fila de Oro lleva un identificador estable, la fecha de ingesta y los archivos Bronce de los que viene. "
        "Las tablas <font face='Courier'>linaje_oro.csv</font> (3,318 filas publicadas) y "
        "<font face='Courier'>linaje_geo.csv</font> (28,748 filas publicadas) bajan celda por celda hasta el registro "
        "Plata, el archivo Bronce y su SHA-256. El comando de verificación recalcula los hashes y falla si un archivo "
        "cambió o desapareció:")
    C.codigo("cd E1/e1\npython -m src.linaje --verificar\npython -m src.linaje panel_colima_mensual 2026-09-01   # rastrear una fila")

    # ---------------- 7. Optimización
    C.h1("7. Optimización medida (E3)")
    C.p("Se congeló una copia del pipeline de E2 como línea base y se midieron ambas versiones con los mismos datos, "
        "en procesos separados, con 7 repeticiones y reportando la mediana. La {T:benchmark} resume la corrida oficial "
        "en GitHub Actions. La memoria no mejoró: el primer intento la empeoró entre 31 y 37 % y se corrigió; lo "
        "reportamos tal cual.")
    C.tabla("benchmark", "Benchmark antes vs. después (GitHub Actions, Python 3.12, pandas 2.3.3).", [
        ["Métrica", "Antes", "Después", "Cambio"],
        ["Tiempo, 1 captura (s)", "0.93", "0.78", "−16.3 %"],
        ["Tiempo, 12 capturas acumuladas (s)", "1.05", "0.90", "−13.9 %"],
        ["Pico de memoria Python, 12 capturas (MB)", "19.2", "20.1", "+4.4 % (sin mejora)"],
        ["Corrida sin cambios en Bronce (s)", "0.94", "0.00", "−99.7 % (caché SHA-256)"],
        ["Corridas fallidas ante 5 fallas inyectadas", "4 de 5", "0 de 5", "−100 %"],
        ["Resultados de Plata y Oro", "—", "idénticos", "—"],
    ], [5, 1.4, 1.4, 2.4])

    # ---------------- 8. Resultados analíticos
    C.h1("8. Resultados analíticos")
    C.h2("8.1 Pronóstico a seis meses (pregunta E1)")
    C.p(f"Se usó la serie de ingresos reales de Colima de {mes_anio(r['serie']['desde'])} a "
        f"{mes_anio(r['serie']['hasta'])} ({r['serie']['meses']} meses). Para elegir el modelo se hizo una validación "
        f"con origen móvil [9]: en cada uno de {bt['origenes']} meses, de {mes_anio(bt['desde'])} a "
        f"{mes_anio(bt['hasta'])}, cada modelo se ajustó solo con los datos disponibles hasta ese mes y pronosticó los "
        "seis siguientes. Así el error medido es el que tendría un usuario real. La {T:modelos} compara los cuatro "
        "modelos.")
    filas = [["Modelo", "MAPE", "Mediana APE", "Peor error", "vs. línea base"]]
    for m in bt["modelos"]:
        filas.append([m["modelo"] + (" (elegido)" if m["modelo"] == bt["modelo_elegido"] else ""), pct(m["MAPE"], 2),
                      pct(m["MdAPE"], 2), pct(m["peor"], 2),
                      "—" if m["modelo"].startswith("Ingenuo estacional (") else pct(-m["mejora_vs_base_pct"], 1)])
    C.tabla("modelos", f"Error de pronóstico a 1–6 meses ({bt['origenes']} orígenes × 6 horizontes = "
            f"{eleg['n']} pronósticos por modelo).", filas, [4.4, 1.3, 1.6, 1.4, 1.6])
    C.p(f"El modelo más simple con deriva (el mismo mes del año anterior multiplicado por el crecimiento de los "
        f"últimos 12 meses) fue el más preciso: MAPE de {pct(eleg['MAPE'], 2)}, {pct(eleg['mejora_vs_base_pct'], 0)} "
        f"mejor que la línea base, y su error casi no crece con el horizonte "
        f"({pct(bt['mape_por_horizonte']['1'], 2)} a un mes y {pct(bt['mape_por_horizonte']['6'], 2)} a seis). Holt-"
        "Winters quedó cerca; la regresión con tendencia lineal fue peor que la línea base porque extrapola de más. "
        "El intervalo del 80 % se obtuvo de los percentiles 10 y 90 de los errores reales de la validación para cada "
        "horizonte. La {T:pronostico} y la {F:pronostico} muestran el pronóstico.")
    filas = [["Mes", "Pronóstico", "Intervalo 80 %", "Mismo mes 2025/26", "Crecimiento anual"]]
    for p in pron:
        filas.append([mes_anio(p["fecha"]).capitalize(), num(p["pronostico"]),
                      f"{num(p['limite_inferior_80'])} – {num(p['limite_superior_80'])}",
                      num(p["mismo_mes_anio_anterior"]), pct(p["crec_anual_esperado_pct"])])
    C.tabla("pronostico", "Pronóstico del índice de ingresos reales al por menor en Colima (2018 = 100).", filas,
            [2.2, 1.6, 2.2, 2, 1.9])
    C.figura("pronostico", IMG / "pronostico.png",
             "Índice de ingresos reales observado (EMEC) y pronóstico a seis meses con intervalo del 80 %.")
    C.p("Lectura para el comerciante: el cierre de 2026 se perfila como el diciembre más alto de la serie, con un "
        f"crecimiento real de alrededor de {pct(crec_esp, 1)}; después vendrá la caída habitual de enero y febrero. "
        "Conviene planear inventario y personal de temporada con esa magnitud y no con la euforia del mes pico.")

    C.h2("8.2 Factores que explican las variaciones (pregunta E2)")
    C.p(f"<b>Temporada.</b> Con la razón a la media móvil centrada (sin 2020–2021) se calcularon los factores "
        f"estacionales de la {F_ref('estacionalidad')}: diciembre está {pct(est['12'] - 100, 0)} arriba de un mes "
        f"promedio y noviembre {pct(est['11'] - 100, 0)} arriba, impulsados por El Buen Fin y el aguinaldo; febrero "
        f"({pct(est['2'] - 100, 0)}) y septiembre ({pct(est['9'] - 100, 0)}) son los meses más débiles.")
    C.figura("estacionalidad", IMG / "estacionalidad.png",
             "Índice estacional de los ingresos al por menor en Colima (mes promedio = 100; 2008–2019 y 2022–2026).")
    C.p(f"<b>Diseño factorial 2×2.</b> La respuesta es el crecimiento anual de los ingresos; los factores son la "
        f"temporada (alta: julio, agosto, noviembre y diciembre) y el nivel de la TIIE (alta si está en o por encima de "
        f"su mediana). Se usaron {an['meses']} meses, excluyendo {an['excluye']} porque la pandemia distorsiona los "
        "crecimientos anuales. La {T:anova} presenta el ANOVA de dos vías y la {F:factorial} las medias por celda.")
    e = an["efectos"]
    C.tabla("anova", "ANOVA de dos vías (tipo II) del crecimiento anual de los ingresos.", [
        ["Efecto", "Suma de cuadrados", "F (1 gl)", "Valor p", "Conclusión"],
        ["Temporada", num(e["temporada"]["SS"], 2), num(e["temporada"]["F"], 2), valor_p(e["temporada"]["p"]),
         "Sin efecto en el crecimiento"],
        ["Nivel de TIIE", num(e["tiie"]["SS"], 2), num(e["tiie"]["F"], 2), valor_p(e["tiie"]["p"]),
         "Efecto significativo"],
        ["Temporada × TIIE", num(e["interaccion"]["SS"], 2), num(e["interaccion"]["F"], 2),
         valor_p(e["interaccion"]["p"]), "Sin interacción"],
    ], [2.4, 2, 1.4, 1.4, 3])
    C.figura("factorial", IMG / "factorial.png", "Crecimiento anual promedio por temporada y nivel de TIIE.",
             ancho=ANCHO * 0.75)
    C.p(f"Que la temporada no afecte el <i>crecimiento anual</i> es lo esperado: al comparar cada mes con el mismo mes "
        f"del año anterior, la estacionalidad se cancela. Lo relevante es que con tasas altas el comercio crece en "
        f"promedio {pct(tiie_alta)} y con tasas bajas {pct(tiie_baja)}. Los supuestos se cumplen a medias: las "
        f"varianzas son homogéneas (Levene, p = {an['levene_p']:.2f}), pero los residuos no son normales (Shapiro-Wilk, "
        f"p {valor_p(an['shapiro_p_residuos'])}) y tienen autocorrelación ({an['autocorrelacion_residuos_lag1']:.2f} "
        "a un mes), lo que vuelve optimistas los valores p del ANOVA.")
    C.p("Por eso se confirmó con una regresión del crecimiento anual sobre la TIIE, la inflación anual y la variación "
        "anual del tipo de cambio, con errores estándar Newey-West [10] robustos a la autocorrelación "
        "({T:regresion}).")
    C.tabla("regresion", f"Regresión del crecimiento anual de los ingresos ({rg['meses']} meses, R² = {rg['r2']:.2f}).", [
        ["Variable", "Coeficiente", "Error Newey-West", "Valor p", "Interpretación"],
        ["Constante", num(co["constante"]["beta"], 2), num(co["constante"]["se_nw"], 2), valor_p(co["constante"]["p"]), "—"],
        ["TIIE (puntos)", num(co["tiie"]["beta"], 2), num(co["tiie"]["se_nw"], 2), valor_p(co["tiie"]["p"]),
         "+1 punto de tasa → menos crecimiento"],
        ["Inflación anual (%)", num(co["inflacion_anual"]["beta"], 2), num(co["inflacion_anual"]["se_nw"], 2),
         valor_p(co["inflacion_anual"]["p"]), "Asociación positiva, débil"],
        ["Tipo de cambio, var. anual (%)", num(co["tc_var_anual"]["beta"], 3), num(co["tc_var_anual"]["se_nw"], 3),
         valor_p(co["tc_var_anual"]["p"]), "Depreciación → menos crecimiento"],
    ], [3, 1.6, 1.9, 1.2, 3.2])
    C.p(f"La TIIE es el factor más claro: cada punto adicional se asocia con {abs(co['tiie']['beta']):.2f} puntos "
        "porcentuales menos de crecimiento anual. Una depreciación del peso también resta. El signo positivo de la "
        "inflación no significa que la inflación ayude: las ventas se miden en términos reales y los periodos de mayor "
        "inflación coincidieron con la recuperación de 2022. Son asociaciones, no efectos causales, y el modelo explica "
        f"solo el {rg['r2'] * 100:.0f} % de la variación; el resto depende de factores locales como el turismo.")

    C.h2("8.3 Colima frente a sus vecinos (pregunta E3)")
    sin = {x["entidad"]: x for x in cr["crec_anual_sin_pandemia"]}
    filas = [["Entidad", "Crec. anual medio*", "Volatilidad (DE)", "Últimos 12 meses", "Cambio vs. 2019",
              "Correlación con Colima"]]
    for ent in ["Colima", "Jalisco", "Michoacán", "Nayarit"]:
        filas.append([ent, pct(sin[ent]["mean"]), f"{sin[ent]['std']:.2f} pp", pct(cr["crec_anual_ultimos_12m"][ent]),
                      pct(cr["cambio_vs_2019_pct"][ent]), "—" if ent == "Colima" else f"{cr['correlacion_con_colima'][ent]:.2f}"])
    C.tabla("regional", "Comparación regional de los ingresos reales al por menor (*2016–2026 sin 2020-03 a 2021-12).",
            filas, [1.8, 1.8, 1.7, 1.7, 1.6, 1.8])
    C.figura("regional", IMG / "comparacion_regional.png",
             "Crecimiento anual de los ingresos al por menor por entidad (media móvil de 12 meses).")
    C.p(f"Los cuatro estados siguen el mismo ciclo ({F_ref('regional')}): la caída de 2020, el rebote de 2021–2022 y la "
        "desaceleración hasta 2025. Fuera de la pandemia, el crecimiento de Colima no es estadísticamente distinto al de "
        f"sus vecinos (Kruskal-Wallis H = {cr['kruskal_wallis']['H']:.2f}, p = {cr['kruskal_wallis']['p']:.2f}). Las "
        f"diferencias están en el detalle: Colima es el menos volátil y en los últimos 12 meses ({cr['periodo_ultimos_12m']}) "
        f"es el que más crece, pero desde 2019 acumula el menor avance ({pct(cr['cambio_vs_2019_pct']['Colima'])} contra "
        f"{pct(cr['cambio_vs_2019_pct']['Michoacán'])} de Michoacán).")
    C.nota("<b>Limitación.</b> E0 planteó un MANOVA con ingresos, personal y remuneraciones por estado. Las series "
           "estatales de personal y remuneraciones de Jalisco, Michoacán y Nayarit no se configuraron en la captura, por lo "
           "que la comparación se hizo solo con ingresos. Agregarlas es un cambio de configuración en "
           "<font face='Courier'>E0/config/fuentes.json</font> (sección 12.4).")

    C.h2("8.4 Validación con el sector")
    ent = cfg.get("entrevista")
    if ent:
        C.p(f"El {escape(ent.get('fecha', ''))} se entrevistó a {escape(ent.get('persona', ''))}, "
            f"{escape(ent.get('negocio', ''))} en {escape(ent.get('municipio', ''))}. Hallazgos:")
        C.vinetas([escape(h) for h in ent.get("hallazgos", [])])
        if ent.get("contraste"):
            C.p(escape(ent["contraste"]))
    else:
        C.nota("<b>Pendiente.</b> La entrevista de campo planeada en E0 (guion en "
               "<font face='Courier'>E0/docs/E0/propuesta.md</font>, sección 2) debe contrastarse aquí con los "
               "resultados: si el comerciante confirma diciembre y noviembre como meses fuertes, febrero como el más "
               "débil y el efecto del crédito caro en sus compras.")

    # ---------------- 9. Dataset
    C.h1("9. Dataset publicado")
    C.p("El dataset limpio se publica como Release de GitHub (versión vigente <b>dataset-v1.0.1</b>) con licencia "
        "Creative Commons Atribución 4.0 [11], metadatos Frictionless Data Package [13], archivo CITATION.cff, "
        "diccionario de datos, sumas SHA-256 y un <i>datasheet</i> según Gebru et al. [14] "
        "(<font face='Courier'>E3/e3/docs/E3/datasheet.md</font>). El script de publicación se niega a publicar si "
        "detecta columnas personales, coordenadas de establecimientos o hexágonos visibles con menos de 3 negocios.")
    C.tabla("dataset", "Archivos del dataset v1.0.1.", [
        ["Archivo", "Filas", "Contenido"],
        ["panel_colima_mensual.csv", "144", "Panel mensual 2015–2026 de Colima con factores, escalamiento y niveles"],
        ["panel_entidades.csv", "564", "Ingresos y crecimiento anual de las 4 entidades"],
        ["comercio_municipios.csv", "10", "Indicadores DENUE por municipio"],
        ["comercio_hexagonos.geojson", "144", "Hexágonos de 1 km publicados (38 suprimidos)"],
        ["linaje_series.csv / linaje_geo.csv", "3,318 / 28,748", "Linaje de cada celda hasta Bronce"],
    ], [3.6, 1.6, 5])

    # ---------------- 10. Manual
    C.h1("10. Manual de reproducción y operación")
    C.p("Esta sección permite que un tercero, sin ayuda del equipo, reproduzca los resultados y opere el observatorio.")
    C.h2("10.1 Requisitos")
    C.vinetas([
        "Python 3.12 (probado también con 3.13 en Windows), git y una cuenta de GitHub.",
        "Tres tokens gratuitos: API de Indicadores del INEGI [2], API del SIE de Banxico [3] y API del DENUE [4]. Se "
        "solicitan con un correo en la página de cada servicio.",
        "Sin costo de infraestructura: el repositorio es público y GitHub Actions no cobra minutos a repositorios "
        "públicos en sus máquinas estándar.",
    ])
    C.h2("10.2 Puesta en marcha en GitHub (operación normal)")
    C.vinetas([
        "Hacer <i>fork</i> del repositorio o clonarlo en una cuenta propia.",
        "En <b>Settings → Secrets and variables → Actions</b> crear INEGI_TOKEN, BANXICO_TOKEN y DENUE_TOKEN.",
        "En <b>Settings → Actions → General</b> permitir lectura y escritura al GITHUB_TOKEN (el workflow guarda los datos).",
        "En la pestaña <b>Actions</b> ejecutar <i>Captura Bronce, pipeline Plata-Oro y capa geoespacial</i> con "
        "<b>Run workflow</b>. Tarda cerca de 8 minutos y al terminar hace un commit con Bronce, Plata, Oro, mapas y "
        "pronóstico actualizados.",
        "Desde ese momento corre solo cada lunes a las 07:17 hora de Colima. El DENUE se recaptura solo el primer lunes "
        "de cada mes.",
    ])
    C.tabla("workflows", "Workflows de GitHub Actions.", [
        ["Workflow", "Cuándo", "Qué hace"],
        ["captura-bronce.yml", "Lunes 07:17 y manual", "Pruebas → extracción → E1 → E2 → verificación de linaje → E4 → commit"],
        ["benchmark-e3.yml", "Manual", "Benchmark antes/después y commit de benchmark.md"],
        ["publicar-dataset.yml", "Manual (pide versión)", "Arma el paquete del dataset y crea el Release"],
        ["notebook-e1.yml", "Manual", "Ejecuta limpieza.ipynb con datos reales y guarda sus salidas"],
    ], [2.6, 2.4, 5.2])
    C.h2("10.3 Ejecución local")
    C.codigo("git clone https://github.com/XFNeons/observatorio-comercio-colima.git\n"
             "cd observatorio-comercio-colima\n"
             "python -m venv .venv\n"
             "source .venv/bin/activate          # Windows: .\\.venv\\Scripts\\Activate.ps1\n"
             "pip install -r E0/requirements.txt -r E1/e1/requirements.txt \\\n"
             "            -r E2/e2/requirements.txt -r tablero/requirements.txt")
    C.p("Cada capa se puede correr por separado. Sin tokens, los modos <font face='Courier'>--demo</font> usan Bronce "
        "sintética con el mismo formato que las APIs.")
    C.tabla("comandos", "Comandos de operación por capa.", [
        ["Paso", "Carpeta", "Comando"],
        ["Validar configuración", "E0", "python src/extractor_bronce.py --dry-run"],
        ["Capturar Bronce (tokens en variables de entorno)", "E0",
         "python src/extractor_bronce.py [--fuente inegi|banxico]"],
        ["Capturar DENUE", "E0", "python ../E2/e2/src/extractor_denue.py"],
        ["Bronce → Plata → Oro", "E1/e1", "python -m src.pipeline [--demo] [--forzar]"],
        ["Capa geoespacial", "E2/e2", "python -m src.geo [--demo]"],
        ["Verificar linaje", "E1/e1", "python -m src.linaje --verificar"],
        ["Pronóstico y pruebas estadísticas", "E4/e4", "python -m src.analisis"],
        ["Benchmark", "raíz", "python E3/e3/src/benchmark.py --repeticiones 7"],
        ["Publicar dataset", "raíz", "python E3/e3/src/publicar.py --version 1.0.2"],
        ["Este reporte", "raíz", "python E4/e4/src/reporte.py"],
        ["Tablero", "raíz", "streamlit run tablero/app.py"],
        ["Pruebas", "cada paquete", "python -m unittest discover -s tests -v"],
    ], [3.4, 1.4, 5.4])
    C.h2("10.4 Tareas de mantenimiento")
    C.tabla("mantenimiento", "Calendario de operación.", [
        ["Frecuencia", "Tarea", "Responsable"],
        ["Semanal (automático)", "Revisar que la corrida del lunes esté en verde; GitHub avisa por correo si falla",
         "Operador"],
        ["Mensual", "Revisar la cuarentena (cuarentena/cuarentena.csv) y el pronóstico nuevo cuando INEGI publique la EMEC",
         "Analista"],
        ["Trimestral", "Publicar una nueva versión del dataset (publicar-dataset.yml) y actualizar el datasheet", "Analista"],
        ["Anual", "Renovar tokens si expiran; revisar términos de uso y claves de series en fuentes.json", "Operador"],
        ["Al cambiar el código", "Correr las pruebas y el benchmark; comparar que Oro no cambie sin explicación", "Desarrollo"],
    ], [2.2, 6.2, 1.8])
    C.h2("10.5 Solución de problemas")
    C.p("La {T:problemas} reúne los fallos reales que encontramos al operar el sistema y cómo resolverlos.")
    C.tabla("problemas", "Fallos conocidos y su solución.", [
        ["Síntoma en el log", "Causa", "Solución"],
        ["INEGI responde 400 «No se encontraron resultados»", "Fuente BIE en lugar de BIE-BISE o área mal escrita",
         "Usar \"banco\": \"BIE-BISE\" y área de 2 dígitos (06 = Colima)"],
        ["Banxico «Token inválido»", "Token vencido o pegado con espacios", "Regenerar el token y actualizar el secret"],
        ["Read timeout del DENUE", "Consulta Cuantificar lenta", "Ya no detiene el workflow; reintentar a mano"],
        ["Serie con pocos periodos nuevos", "INEGI cambió o discontinuó la clave", "Buscar la clave vigente y actualizar fuentes.json"],
        ["Registros en cuarentena", "Regla de calidad violada", "Leer la columna motivo; corregir la fuente o la regla"],
        ["«rejected (fetch first)» al guardar", "Dos workflows escribieron a la vez", "Volver a ejecutar; ya hace pull --rebase"],
        ["linaje --verificar falla", "Un archivo Bronce cambió o se borró", "Restaurarlo desde git; Bronce es inmutable"],
    ], [3.3, 3, 4])
    C.h2("10.6 Cómo extender el observatorio")
    C.vinetas([
        "<b>Nueva serie de INEGI o Banxico:</b> agregar su clave en <font face='Courier'>E0/config/fuentes.json</font>, su "
        "regla en el esquema Pandera de E1 y su columna en Oro; las pruebas sintéticas indican qué falta.",
        "<b>Nuevo estado de comparación:</b> repetir la serie EMEC con otro código de área.",
        "<b>Nuevo modelo de pronóstico:</b> agregar una función al diccionario MODELOS de "
        "<font face='Courier'>E4/e4/src/analisis.py</font>; entra solo a la validación con origen móvil.",
    ])

    # ---------------- 11. PSP
    C.h1("11. Calidad del proceso (PSP)")
    C.p("Durante el proyecto se registraron tiempos y defectos con el formato del Personal Software Process [15] en las "
        "carpetas <font face='Courier'>calidad/</font>. La {T:defectos} resume los defectos más importantes; la mayoría "
        "se inyectaron en diseño por suposiciones sobre las APIs y se removieron hasta probar con datos reales.")
    C.tabla("defectos", "Defectos relevantes registrados.", [
        ["Tipo", "Inyección → remoción", "Defecto", "Lección"],
        ["Entorno", "Diseño → pruebas", "La API de INEGI exigía la fuente BIE-BISE", "Probar contra la API real desde el día 1"],
        ["Datos", "Diseño → pruebas", "La clave 628194 del INPC dejó de actualizarse en 2024", "Vigilar la fecha del último dato"],
        ["Sistema", "Diseño → pruebas", "Un timeout del DENUE detenía todo el workflow", "Aislar fuentes lentas"],
        ["Función", "Diseño → revisión", "El linaje publicado revelaba conteos suprimidos", "Revisar la privacidad en todos los archivos"],
        ["Verificación", "Codificación → pruebas", "category duplicaba cadenas: +31–37 % de memoria", "Medir antes de afirmar una mejora"],
    ], [1.4, 2.2, 3.6, 3])

    # ---------------- 12. Modelo de negocio
    C.h1("12. Modelo de negocio y sostenibilidad")
    C.h2("12.1 Propuesta de valor")
    C.p("Un micronegocio no puede pagar un analista ni un estudio de mercado. El observatorio le da, gratis y cada mes, "
        "tres respuestas que hoy no tiene: cuánto venderá el comercio de Colima en los próximos meses, cómo le afectan "
        "las tasas de interés y dónde está su competencia. Para la cámara y el gobierno estatal es un insumo verificable "
        "para orientar crédito, campañas como El Buen Fin y apoyos por municipio.")
    C.h2("12.2 Lienzo del modelo de negocio")
    C.tabla("lienzo", "Lienzo del modelo de negocio del OCMC.", [
        ["Bloque", "Definición"],
        ["Segmentos", "Comerciantes minoristas (14,401 establecimientos); CANACO SERVYTUR Colima; Secretaría de Desarrollo "
         "Económico; ayuntamientos; cajas populares y bancos locales; academia"],
        ["Propuesta de valor", "Pronóstico mensual a 6 meses con error medido (≈2 %), factores explicativos, mapa de "
         "competencia y dataset abierto con linaje"],
        ["Canales", "Tablero web, boletín mensual en PDF distribuido por la cámara, Release de datos en GitHub"],
        ["Relación", "Autoservicio gratuito; talleres trimestrales de planeación de inventario"],
        ["Fuentes de ingreso", "Modelo freemium: lo público es gratis; reportes a la medida (ubicación de un nuevo negocio, "
         "análisis por giro o municipio) y convenios anuales con la cámara o ayuntamientos"],
        ["Recursos clave", "Pipeline automatizado, APIs oficiales, conocimiento estadístico, repositorio público"],
        ["Actividades clave", "Operación semanal, revisión de calidad, actualización de modelos, difusión"],
        ["Socios clave", "INEGI y Banxico (datos), Instituto Tecnológico de Colima (residencias y servicio social), CANACO"],
        ["Costos", "Infraestructura $0; tiempo de operación de 4 a 6 horas al mes; diseño del boletín"],
    ], [2.2, 8])
    C.h2("12.3 Costos y sostenibilidad financiera")
    C.p("El costo de operación es casi nulo. La corrida semanal dura cerca de 8 minutos (unos 35 minutos al mes); en un "
        "repositorio público no se cobran, e incluso en uno privado cabrían en los 2,000 minutos mensuales del plan "
        "gratuito de GitHub. Las tres APIs son gratuitas y el tablero puede alojarse en un servicio gratuito para "
        "aplicaciones Streamlit. El costo real es humano: 4 a 6 horas al mes de revisión y difusión.")
    C.p("Propuesta para cubrirlo, sujeta a validación con los clientes: (1) un convenio anual con la cámara o el "
        "gobierno estatal que pague el boletín mensual y dos talleres; (2) reportes a la medida para quien abre o "
        "reubica un negocio, apoyados en el mapa de competencia del DENUE; y (3) mientras tanto, operación por "
        "estudiantes del Tecnológico mediante servicio social o residencias profesionales, con este manual como guía.")
    C.h2("12.4 Riesgos y hoja de ruta")
    C.tabla("riesgos", "Riesgos de sostenibilidad y mitigación.", [
        ["Riesgo", "Mitigación"],
        ["Cambios en las APIs o claves de INEGI y Banxico", "Configuración externa, pruebas, cuarentena y alerta por correo si falla el workflow"],
        ["Dependencia de una sola persona", "Manual de operación, pruebas automatizadas y repositorio público"],
        ["Mal uso de los datos (p. ej., identificar negocios)", "Minimización, supresión de celdas pequeñas, licencia y datasheet con usos no recomendados"],
        ["Pronóstico usado como certeza", "Siempre se publica con intervalo y con su error histórico"],
        ["Fin del semestre", "Transferir el repositorio a una organización del Tecnológico o de la cámara"],
    ], [4, 6.2])
    C.p("Siguientes pasos: (1) agregar personal y remuneraciones de los estados vecinos para el análisis multivariado; "
        "(2) incorporar la ocupación hotelera de Manzanillo como factor turístico; (3) probar un SARIMAX con la TIIE como "
        "regresor; (4) desagregar por subsector (abarrotes, ropa, farmacias); y (5) enviar alertas automáticas cuando el "
        "dato observado salga del intervalo pronosticado.")

    # ---------------- 13. Relatoría final
    C.h1("13. Relatoría final de aprendizaje")
    C.tabla("aprendizajes", "Qué aprendimos en cada entrega.", [
        ["Entrega", "Lo que funcionó", "Lo que nos costó", "Lo que haríamos distinto"],
        ["E0", "Definir una pregunta con cliente y métrica de éxito desde el inicio", "Encontrar las claves correctas de "
         "las series en las APIs", "Probar la API real antes de diseñar el resto"],
        ["E1", "Validación perezosa con cuarentena: nada se pierde y todo se explica", "Decidir cuándo un atípico es "
         "error y cuándo es la pandemia", "Documentar las decisiones en el notebook al mismo tiempo que el código"],
        ["E2", "La minimización y la supresión de celdas pequeñas como parte del diseño", "Tiempos de respuesta del DENUE",
         "Separar desde el inicio las fuentes lentas del flujo principal"],
        ["E3", "Benchmark con línea base congelada y repeticiones", "Una optimización empeoró la memoria", "Medir en el "
         "mismo entorno que producción antes de reportar"],
        ["E4", "El modelo más simple ganó y se puede explicar a un comerciante", "Pasar de resultados técnicos a un "
         "mensaje de negocio en 7 minutos", "Validar con usuarios reales a lo largo del proyecto, no solo al final"],
    ], [1, 3, 3, 3.2])
    C.p("La lección más importante fue que la ingeniería de datos se pone a prueba con datos reales. Con datos "
        "sintéticos todo funcionaba; los problemas aparecieron cuando las APIs respondieron distinto a lo documentado, "
        "una serie se discontinuó y un servicio tardó más de un minuto. Por eso el diseño final privilegia la "
        "resiliencia (cuarentena, fuentes aisladas, caché incremental) y la honestidad: reportamos la memoria que no "
        "mejoró, el modelo que perdió contra la línea base y las preguntas que no pudimos responder completas.")
    C.p("También aprendimos que la trazabilidad no es un extra. Poder bajar de una celda del pronóstico hasta el JSON "
        "original con su huella SHA-256 nos permitió encontrar errores rápido y es lo que hace confiable el dataset para "
        "un tercero.")

    # ---------------- 14. Conclusiones
    C.h1("14. Conclusiones")
    C.p(f"El observatorio responde las tres preguntas planteadas en E0. El comercio al por menor de Colima crecerá "
        f"alrededor de {pct(crec_esp)} real anual en los próximos meses, con un diciembre de 2026 récord, y el pronóstico "
        f"tiene un error medido de {pct(eleg['MAPE'], 2)}, muy por debajo de la meta del 5 %. Las tasas de interés son "
        "el factor macroeconómico más claro detrás de sus variaciones, y la temporada define el nivel de ventas pero no "
        "su crecimiento. Colima se mueve al ritmo de la región, con menor volatilidad y un repunte reciente.")
    C.p("Técnicamente, el sistema es automático, validado, trazable, eficiente y publicable: corre cada semana sin costo, "
        "aísla los errores sin detenerse, explica el origen de cada dato y entrega un dataset abierto con su "
        "documentación. Con el manual de la sección 10, un tercero puede reproducirlo y operarlo.")

    # ---------------- declarativa IA
    C.h1("Declarativa sobre el uso de inteligencia artificial")
    C.p("En este proyecto se utilizó Claude (Anthropic) como asistente de programación y redacción. Se usó para: "
        "proponer y revisar código de los extractores, el pipeline, las pruebas y los workflows; diagnosticar errores de "
        "las APIs y de GitHub Actions; redactar borradores de la documentación (fichas de entrega, relatorías, datasheet "
        "y este reporte); y generar las figuras y el análisis estadístico a partir de los datos del propio pipeline.")
    C.p("Todas las cifras del reporte provienen de los archivos generados por el pipeline en el repositorio "
        "(reportes de calidad, benchmark y E4/e4/data/resultados.json) y pueden verificarse con los comandos de la "
        "sección 10. El equipo revisó el contenido, tomó las decisiones de diseño, ejecutó y verificó las corridas en "
        "GitHub Actions y es responsable del resultado final.")

    # ---------------- referencias
    C.h1("Referencias")
    refs = [
        "INEGI, «Encuesta Mensual sobre Empresas Comerciales (EMEC). Base 2018», Instituto Nacional de Estadística y "
        "Geografía, Aguascalientes, México. [En línea]. Disponible: https://www.inegi.org.mx/programas/emec/2018/. "
        "[Accedido: 2 dic. 2026].",
        "INEGI, «API del Banco de Indicadores». [En línea]. Disponible: "
        "https://www.inegi.org.mx/servicios/api_indicadores.html. [Accedido: 2 dic. 2026].",
        "Banco de México, «API del Sistema de Información Económica (SIE)». [En línea]. Disponible: "
        "https://www.banxico.org.mx/SieAPIRest/service/v1/. [Accedido: 2 dic. 2026].",
        "INEGI, «API del Directorio Estadístico Nacional de Unidades Económicas (DENUE)». [En línea]. Disponible: "
        "https://www.inegi.org.mx/servicios/api_denue.html. [Accedido: 2 dic. 2026].",
        "INEGI, «Términos de Libre Uso de la Información del INEGI». [En línea]. Disponible: "
        "https://www.inegi.org.mx/inegi/terminos.html. [Accedido: 2 dic. 2026].",
        "N. Bantilan, «pandera: Statistical data validation of pandas dataframes», en <i>Proc. 19th Python in Science "
        "Conf. (SciPy 2020)</i>, 2020, pp. 116–124.",
        "R. J. A. Little y D. B. Rubin, <i>Statistical Analysis with Missing Data</i>, 3a ed. Hoboken, NJ, EE. UU.: "
        "Wiley, 2019.",
        "F. T. Liu, K. M. Ting y Z.-H. Zhou, «Isolation forest», en <i>Proc. 8th IEEE Int. Conf. Data Mining (ICDM)</i>, "
        "2008, pp. 413–422.",
        "R. J. Hyndman y G. Athanasopoulos, <i>Forecasting: Principles and Practice</i>, 3a ed. Melbourne, Australia: "
        "OTexts, 2021. [En línea]. Disponible: https://otexts.com/fpp3/.",
        "W. K. Newey y K. D. West, «A simple, positive semi-definite, heteroskedasticity and autocorrelation consistent "
        "covariance matrix», <i>Econometrica</i>, vol. 55, no. 3, pp. 703–708, 1987.",
        "Creative Commons, «Attribution 4.0 International (CC BY 4.0)». [En línea]. Disponible: "
        "https://creativecommons.org/licenses/by/4.0/legalcode. [Accedido: 2 dic. 2026].",
        "Databricks, «What is the medallion lakehouse architecture?». [En línea]. Disponible: "
        "https://docs.databricks.com/en/lakehouse/medallion.html. [Accedido: 2 dic. 2026].",
        "Frictionless Data, «Data Package specification». [En línea]. Disponible: "
        "https://specs.frictionlessdata.io/data-package/. [Accedido: 2 dic. 2026].",
        "T. Gebru <i>et al.</i>, «Datasheets for datasets», <i>Commun. ACM</i>, vol. 64, no. 12, pp. 86–92, 2021.",
        "W. S. Humphrey, <i>PSP: A Self-Improvement Process for Software Engineers</i>. Upper Saddle River, NJ, EE. UU.: "
        "Addison-Wesley, 2005.",
    ]
    for i, t in enumerate(refs, 1):
        C.p(f"[{i}]&nbsp;&nbsp;{t}", REF)
    return C


def F_ref(clave: str) -> str:
    return "{F:" + clave + "}"


def main() -> Path:
    cfg = json.loads((DOCS / "reporte_config.json").read_text(encoding="utf-8"))
    r = json.loads((E4 / "data" / "resultados.json").read_text(encoding="utf-8"))
    C = contenido(cfg, r)
    toc = TableOfContents()
    toc.levelStyles = [ParagraphStyle("toc1", fontName="Arial-Bold", fontSize=11, leading=13.5, leftIndent=0),
                       ParagraphStyle("toc2", fontName="Arial", fontSize=10.5, leading=12.5, leftIndent=18)]
    story = portada(cfg) + [Paragraph("Contenido", ParagraphStyle("tt", parent=H1, keepWithNext=False)), toc,
                            PageBreak()] + C.story()
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    Documento(SALIDA).multiBuild(story)
    return SALIDA


if __name__ == "__main__":
    print(main())
