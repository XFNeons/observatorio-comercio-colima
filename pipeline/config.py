"""Rutas y parámetros del Observatorio de la Peluquería (TDL).

Los datos del negocio (servicios, precios, horario, personal, ubicación) viven en
config/negocio.json para que la dueña los cambie sin tocar código; las fuentes públicas
en config/fuentes.json.
"""
from __future__ import annotations

import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PAQUETE = REPO                                           # compatibilidad con código anterior
NEGOCIO = json.loads((REPO / "config" / "negocio.json").read_text(encoding="utf-8"))
FUENTES = json.loads((REPO / "config" / "fuentes.json").read_text(encoding="utf-8"))

DATOS = REPO / "data"
BRONCE = DATOS / "bronce"
BRONCE_CITAS = BRONCE / "citas"                          # libreta capturada en Excel (fuente del negocio)
PLATA = DATOS / "plata"
ORO = DATOS / "oro"
CUARENTENA = DATOS / "cuarentena"
REPORTES = DATOS / "reportes"
IMG = REPO / "docs" / "img"
CALIDAD = REPO / "calidad"

BRONCE_INPC = BRONCE / "banxico" / "inpc_general_nacional"
BRONCE_DENUE = BRONCE / "denue"
BRONCE_CLIMA = BRONCE / "clima"
PREFIJO_DENUE = "peluquerias_"

# DENUE: SCIAN 812110 "Salones y clínicas de belleza y peluquerías"
SCIAN = {"sector": "81", "subsector": "812", "rama": "8121", "clase": "812110"}
ENTIDAD = "06"
MUNICIPIOS = {
    "001": "Armería", "002": "Colima", "003": "Comala", "004": "Coquimatlán",
    "005": "Cuauhtémoc", "006": "Ixtlahuacán", "007": "Manzanillo", "008": "Minatitlán",
    "009": "Tecomán", "010": "Villa de Álvarez",
}
ESTRATOS = {1: "0 a 5 personas", 2: "6 a 10 personas", 3: "11 a 30 personas", 4: "31 a 50 personas",
            5: "51 a 100 personas", 6: "101 a 250 personas", 7: "251 y más personas"}
LAT_MIN, LAT_MAX = 18.60, 19.60
LON_MIN, LON_MAX = -104.75, -103.45

DIAS = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]
DIAS_ES = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
MESES_ES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]

NO_REGISTRADO = "No registrado"   # valor por defecto cuando el archivo no trae canal, estilista o pago
COLUMNAS_PLANTILLA = ["id_cita", "fecha", "hora_inicio", "servicio", "estilista", "cliente_id", "canal",
                      "estado", "precio", "propina", "metodo_pago"]
FECHA_MIN = "2015-01-01"
HORIZONTE_MESES = 6


def horario(dia_idx: int) -> tuple[int, int] | None:
    """Minutos desde medianoche de apertura y cierre para el día (0 = lunes), o None si cierra."""
    h = NEGOCIO["horario"][DIAS[dia_idx]]
    if not h:
        return None
    a, c = ([int(x) for x in t.split(":")] for t in h)
    return a[0] * 60 + a[1], c[0] * 60 + c[1]


def minutos_abiertos(dia_idx: int) -> int:
    h = horario(dia_idx)
    return 0 if h is None else h[1] - h[0]


def asegurar_carpetas() -> None:
    for c in (BRONCE_CITAS, BRONCE_CLIMA, PLATA, ORO, CUARENTENA, REPORTES, IMG):
        c.mkdir(parents=True, exist_ok=True)
