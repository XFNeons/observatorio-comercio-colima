"""Publica el dataset curado del observatorio (capa Oro de E1 y E2) con licencia abierta.

Genera E3/e3/dataset/:
    datos/                    tablas en CSV (y GeoJSON para las capas geográficas)
    LICENSE.md                CC BY 4.0 + condiciones de las fuentes (INEGI, Banxico)
    README.md                 descripción corta y cómo citar
    datapackage.json          metadatos estándar Frictionless Data (esquema de cada tabla)
    diccionario_datos.csv     descripción de cada columna
    ESTADISTICAS.md           filas, cobertura temporal y faltantes por tabla (automático)
    SHA256SUMS.txt            huellas para verificar la descarga
    CITATION.cff              cita en formato estándar
y el paquete descargable dist/ocmc-dataset-v<versión>.zip (se adjunta al Release de GitHub).

Antes de publicar revisa privacidad: ninguna columna de contacto o nombre, sin coordenadas de
establecimientos individuales y sin hexágonos con conteos menores al umbral.

Uso (desde la raíz del repo):
    python E3/e3/src/publicar.py --version 1.0.0
    python E3/e3/src/publicar.py --demo          # con datos sintéticos, en una carpeta temporal
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[3]
E3 = RAIZ / "E3" / "e3"
TITULO = "Observatorio del Comercio al por Menor en Colima — dataset curado"
NOMBRE = "ocmc-comercio-menor-colima"
AUTORES = [{"family-names": "García Morales", "given-names": "Andrik Huemanc",
            "affiliation": "Instituto Tecnológico de Colima"}]   # agregar al resto del equipo
REPO_URL = "https://github.com/XFNeons/observatorio-comercio-colima"

# tabla publicada -> (archivo de origen relativo a la raíz, descripción)
TABLAS = {
    "panel_colima_mensual.csv": ("E1/e1/data/oro/panel_colima_mensual.csv",
                                 "Panel mensual de Colima: ingresos, personal y remuneraciones del comercio al por menor "
                                 "(EMEC, índice 2018=100), INPC, TIIE y tipo de cambio; con variables escaladas, "
                                 "discretizadas y jerarquía de tiempo. Insumo de pronóstico (E1) y experimento factorial (E2)."),
    "panel_entidades.csv": ("E1/e1/data/oro/panel_entidades.csv",
                            "Panel mensual por entidad (Colima, Jalisco, Michoacán, Nayarit) para comparación multivariada."),
    "linaje_series.csv": ("E1/e1/data/oro/linaje_oro.csv",
                          "Linaje celda por celda de los paneles: registro de Plata, archivo y periodo en Bronce, SHA-256 y fecha de ingesta."),
    "parametros_escalado.json": ("E1/e1/data/oro/parametros_escalado.json",
                                 "Mínimo, máximo, media y desviación usados en Min-Max y Z-score (periodo de entrenamiento)."),
    "comercio_municipios.csv": ("E2/e2/data/oro/comercio_municipios.csv",
                                "Indicadores del comercio al por menor por municipio de Colima a partir del DENUE."),
    "comercio_municipios.geojson": ("E2/e2/data/oro/comercio_municipios.geojson",
                                    "Indicadores por municipio con polígonos del Marco Geoestadístico (si estaba disponible)."),
    "comercio_hexagonos.geojson": ("E2/e2/data/oro/comercio_hexagonos.geojson",
                                   "Densidad de establecimientos en hexágonos de 1 km de lado; celdas con menos de 3 suprimidas."),
    "comparativo_estados.csv": ("E2/e2/data/oro/comparativo_estados.csv",
                                "Estructura del comercio al por menor por estrato y subsector en 4 estados (DENUE, Cuantificar)."),
    "linaje_geo.csv": ("E2/e2/data/oro/linaje_geo.csv",
                       "Linaje de las tablas geográficas: fila de Oro -> CLEE -> archivo Bronce."),
}

DESCRIPCIONES = {
    "id_fila_oro": "Identificador estable de la fila (SHA-1 de tabla + llaves)",
    "fecha_ingesta": "Fecha y hora UTC de la captura Bronce más reciente que alimenta la fila",
    "archivos_bronce": "Archivos crudos de origen, separados por ';'",
    "fecha": "Mes (día 1) al que corresponde el dato", "conjunto": "entrenamiento o prueba (últimos 12 meses)",
    "entidad": "Entidad federativa", "region": "Región (jerarquía geográfica)", "sector": "Sector SCIAN",
    "mes": "Mes del año (1-12)", "trimestre": "Trimestre (AAAA-Tn)", "semestre": "Semestre (AAAA-Sn)", "anio": "Año",
    "temporada": "alta (jul, ago, nov, dic) o baja", "ingresos_colima": "Índice de ingresos reales por suministro de bienes y servicios, comercio al por menor, Colima (2018=100), limpio",
    "personal_colima": "Índice de personal ocupado, comercio al por menor, Colima (2018=100)",
    "remuneraciones_colima": "Índice de remuneraciones medias reales, comercio al por menor, Colima (2018=100)",
    "inpc": "Índice Nacional de Precios al Consumidor", "tiie": "TIIE a 28 días, promedio mensual (%)",
    "tipo_cambio": "Tipo de cambio FIX, promedio mensual (pesos por dólar)",
    "ingresos_crec_anual": "Crecimiento anual de ingresos (%)", "inflacion_anual": "Inflación anual (%)",
    "atipico_multivariado": "Mes marcado como atípico por Isolation Forest",
    "tiie_nivel": "TIIE alta/baja respecto a la mediana de entrenamiento",
    "inflacion_nivel": "Inflación alta/baja respecto a la mediana de entrenamiento",
    "crecimiento_ingresos": "Tercil del crecimiento anual de ingresos: bajo, medio, alto",
    "ingresos": "Índice de ingresos (2018=100)", "personal": "Índice de personal ocupado (2018=100)",
    "remuneraciones": "Índice de remuneraciones medias reales (2018=100)", "pais": "País",
    "cve_mun": "Clave INEGI del municipio (3 dígitos)", "municipio": "Nombre del municipio",
    "establecimientos": "Número de establecimientos del sector 46", "pct_micro": "% de establecimientos de 0 a 5 personas",
    "pct_altas_recientes": "% con alta en el directorio en los últimos 24 meses",
    "dist_mediana_competidor_m": "Distancia mediana (m) al establecimiento más cercano del mismo subsector",
    "pct_del_estado": "% de los establecimientos del estado", "total_cuantificar": "Conteo oficial del DENUE (Cuantificar)",
    "diferencia_pct": "% de diferencia entre lo descargado y el conteo oficial",
    "area_km2": "Área del municipio (km²)", "establecimientos_por_km2": "Densidad de establecimientos",
    "hex_id": "Identificador del hexágono", "suprimido": "Conteo suprimido por privacidad (menos de 3)",
    "por_km2": "Establecimientos por km² en el hexágono", "tabla": "Tabla de Oro", "columna_oro": "Columna de Oro",
    "transformacion": "Transformación aplicada", "fecha_fuente": "Mes del dato de origen", "serie": "Serie de origen",
    "metodo": "observado, interpolacion_lineal, estacional_escalada o atipico_reemplazado",
    "id_registro": "Identificador del registro en Plata", "id_bronce": "Archivo Bronce + periodo o CLEE",
    "ruta_bronce": "Ruta del archivo Bronce", "sha256_bronce": "SHA-256 del archivo Bronce",
    "origen": "Origen del registro en la integración", "vecino_anterior": "Registro observado anterior (para imputados)",
    "vecino_posterior": "Registro observado posterior (para imputados)", "clee": "Clave Estadística Empresarial (INEGI)",
}
PATRONES = [("_minmax", "Escalado Min-Max [0,1] de {}"), ("_z", "Estandarización Z-score de {}"),
            ("_crec_anual", "Crecimiento anual (%) de {}"), ("pct_estrato_", "% de establecimientos en el estrato {}"),
            ("pct_sub_", "% de establecimientos en el subsector SCIAN {}"), ("sub_", "Establecimientos del subsector SCIAN {}")]
PROHIBIDAS = {"nombre", "razon_social", "telefono", "correo_e", "correo", "sitio_internet", "calle",
              "num_exterior", "num_interior", "colonia", "lat", "lon", "latitud", "longitud"}
UMBRAL_SUPRESION = 3


def describir(col: str) -> str:
    if col in DESCRIPCIONES:
        return DESCRIPCIONES[col]
    for patron, plantilla in PATRONES:
        if patron.startswith(("pct_", "sub_")) and col.startswith(patron):
            return plantilla.format(col[len(patron):])
        if not patron.startswith(("pct_", "sub_")) and col.endswith(patron):
            return plantilla.format(col[: -len(patron)])
    return ""


def tipo_frictionless(serie: pd.Series) -> str:
    if pd.api.types.is_bool_dtype(serie):
        return "boolean"
    if pd.api.types.is_integer_dtype(serie):
        return "integer"
    if pd.api.types.is_float_dtype(serie):
        return "number"
    if pd.api.types.is_datetime64_any_dtype(serie):
        return "datetime"
    return "string"


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def revisar_privacidad(nombre: str, df: pd.DataFrame) -> list[str]:
    problemas = [f"{nombre}: columna prohibida '{c}'" for c in df.columns if c.lower() in PROHIBIDAS]
    if "suprimido" in df and "establecimientos" in df:
        visibles = df.loc[~df["suprimido"].astype(bool), "establecimientos"]
        if (visibles < UMBRAL_SUPRESION).any():
            problemas.append(f"{nombre}: hexágonos visibles con menos de {UMBRAL_SUPRESION} establecimientos")
    return problemas


def leer(origen: Path) -> pd.DataFrame | None:
    if origen.suffix == ".csv":
        return pd.read_csv(origen)
    if origen.suffix == ".geojson":
        props = [f["properties"] for f in json.loads(origen.read_text(encoding="utf-8"))["features"]]
        return pd.DataFrame(props)
    return None


def estadisticas(nombre: str, df: pd.DataFrame) -> list[str]:
    L = [f"### `{nombre}`", "", f"- Filas: **{len(df):,}** · Columnas: **{df.shape[1]}**"]
    if "fecha" in df:
        f = pd.to_datetime(df["fecha"], errors="coerce")
        L.append(f"- Cobertura temporal: {f.min():%Y-%m} a {f.max():%Y-%m}")
    if "fecha_ingesta" in df:
        L.append(f"- Ingesta más reciente: {pd.to_datetime(df['fecha_ingesta'], errors='coerce').max()}")
    faltan = (100 * df.isna().mean()).round(1)
    faltan = faltan[faltan > 0].sort_values(ascending=False).head(8)
    if len(faltan):
        L.append("- Columnas con faltantes (%): " + ", ".join(f"`{c}` {v}" for c, v in faltan.items()))
    return L + [""]


def publicar(version: str, raiz: Path = RAIZ, destino: Path = E3 / "dataset", dist: Path = E3 / "dist") -> dict:
    if destino.exists():
        shutil.rmtree(destino)
    (destino / "datos").mkdir(parents=True)
    dist.mkdir(parents=True, exist_ok=True)
    recursos, diccionario, stats, problemas, publicadas = [], [], [], [], []
    fecha_corte = None

    suprimidos = set()
    hex_origen = raiz / TABLAS["comercio_hexagonos.geojson"][0]
    if hex_origen.exists():
        h = leer(hex_origen)
        suprimidos = set(h.loc[h["suprimido"].astype(bool), "id_fila_oro"])

    for nombre, (rel, descripcion) in TABLAS.items():
        origen = raiz / rel
        if not origen.exists():
            continue
        df = leer(origen)
        if nombre == "linaje_geo.csv" and suprimidos:
            # Publicar qué establecimientos caen en una celda suprimida revelaría su conteo.
            df = df[~(df["tabla"].eq("comercio_hexagonos") & df["id_fila_oro"].isin(suprimidos))]
            filtrado = destino / "datos" / nombre
            df.to_csv(filtrado, index=False)
            origen = filtrado
        if df is not None:
            problemas += revisar_privacidad(nombre, df)
        if origen.parent != destino / "datos":
            shutil.copy(origen, destino / "datos" / nombre)
        publicadas.append(nombre)
        recurso = {"name": Path(nombre).stem.replace("_", "-"), "path": f"datos/{nombre}", "description": descripcion,
                   "format": origen.suffix[1:], "hash": f"sha256:{sha256(origen)}", "bytes": origen.stat().st_size}
        if df is not None:
            recurso["schema"] = {"fields": [{"name": c, "type": tipo_frictionless(df[c]), "description": describir(c)}
                                            for c in df.columns]}
            diccionario += [{"tabla": nombre, "columna": c, "tipo": tipo_frictionless(df[c]), "descripcion": describir(c),
                             "pct_faltantes": round(100 * float(df[c].isna().mean()), 2)} for c in df.columns]
            stats += estadisticas(nombre, df)
            if "fecha_ingesta" in df:
                f = pd.to_datetime(df["fecha_ingesta"], errors="coerce").max()
                fecha_corte = max(filter(pd.notna, [fecha_corte, f]), default=None)
        recursos.append(recurso)

    if not publicadas:
        raise FileNotFoundError("No hay tablas de Oro para publicar. Corre primero los pipelines de E1 y E2.")
    if problemas:
        shutil.rmtree(destino)
        raise RuntimeError("Publicación detenida por privacidad:\n  " + "\n  ".join(problemas))

    hoy = dt.date.today().isoformat()
    corte = str(fecha_corte.date()) if fecha_corte is not None else hoy
    pd.DataFrame(diccionario).to_csv(destino / "diccionario_datos.csv", index=False)
    paquete = {
        "name": NOMBRE, "title": TITULO, "version": version, "created": hoy, "homepage": REPO_URL,
        "description": "Series mensuales del comercio al por menor en Colima y estados vecinos, factores "
                       "macroeconómicos y estructura espacial del comercio (DENUE), limpios, validados y con "
                       "linaje hasta los datos crudos. Fecha de corte: " + corte,
        "licenses": [{"name": "CC-BY-4.0", "title": "Creative Commons Attribution 4.0 International",
                      "path": "https://creativecommons.org/licenses/by/4.0/"}],
        "sources": [{"title": "INEGI, Encuesta Mensual sobre Empresas Comerciales (EMEC)", "path": "https://www.inegi.org.mx"},
                    {"title": "INEGI, Índice Nacional de Precios al Consumidor (INPC)", "path": "https://www.inegi.org.mx"},
                    {"title": "INEGI, Directorio Estadístico Nacional de Unidades Económicas (DENUE)", "path": "https://www.inegi.org.mx"},
                    {"title": "Banco de México, Sistema de Información Económica (SIE)", "path": "https://www.banxico.org.mx"}],
        "contributors": [{"title": f"{a['given-names']} {a['family-names']}", "role": "author"} for a in AUTORES],
        "keywords": ["comercio al por menor", "Colima", "EMEC", "DENUE", "INEGI", "Banxico", "series de tiempo", "geoespacial"],
        "resources": recursos,
    }
    (destino / "datapackage.json").write_text(json.dumps(paquete, indent=2, ensure_ascii=False), encoding="utf-8")
    (destino / "ESTADISTICAS.md").write_text("\n".join([f"# Estadísticas del dataset v{version}", "",
                                                          f"Generado automáticamente el {hoy}. Fecha de corte: {corte}.", "", *stats]),
                                            encoding="utf-8")
    (destino / "LICENSE.md").write_text(LICENCIA.format(anio=hoy[:4]), encoding="utf-8")
    (destino / "README.md").write_text(README.format(titulo=TITULO, version=version, corte=corte, repo=REPO_URL,
                                                     tablas="\n".join(f"| `datos/{n}` | {TABLAS[n][1]} |" for n in publicadas)),
                                       encoding="utf-8")
    (destino / "CITATION.cff").write_text(CITATION.format(titulo=TITULO, version=version, fecha=hoy, repo=REPO_URL,
                                                          autores="".join(f"  - family-names: \"{a['family-names']}\"\n"
                                                                          f"    given-names: \"{a['given-names']}\"\n"
                                                                          f"    affiliation: \"{a['affiliation']}\"\n" for a in AUTORES)),
                                          encoding="utf-8")
    archivos = sorted(p for p in destino.rglob("*") if p.is_file() and p.name != "SHA256SUMS.txt")
    (destino / "SHA256SUMS.txt").write_text("".join(f"{sha256(p)}  {p.relative_to(destino).as_posix()}\n" for p in archivos),
                                            encoding="utf-8")
    paquete_zip = dist / f"{NOMBRE}-v{version}.zip"
    with zipfile.ZipFile(paquete_zip, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(destino.rglob("*")):
            if p.is_file():
                z.write(p, f"{NOMBRE}-v{version}/{p.relative_to(destino).as_posix()}")
    return {"version": version, "corte": corte, "tablas": publicadas, "zip": str(paquete_zip),
            "bytes_zip": paquete_zip.stat().st_size}


LICENCIA = """# Licencia

## Dataset (tablas en `datos/`, metadatos y documentación)

© {anio} Equipo del Observatorio del Comercio al por Menor en Colima, Instituto Tecnológico de Colima.

Se distribuye bajo **Creative Commons Atribución 4.0 Internacional (CC BY 4.0)**:
https://creativecommons.org/licenses/by/4.0/deed.es

Puedes copiar, redistribuir, transformar y usar el dataset para cualquier fin, incluso comercial,
siempre que des el crédito correspondiente, enlaces a la licencia e indiques si hiciste cambios.

## Condiciones de las fuentes de origen (se mantienen)

Este dataset es una **obra derivada** de información pública. Al usarlo también aceptas:

- **INEGI** (EMEC, INPC, DENUE, Marco Geoestadístico): Términos de Libre Uso de la Información del INEGI.
  Debes citar "Fuente: INEGI, <producto>" y no presentar el uso como postura oficial del INEGI.
- **Banco de México** (TIIE, tipo de cambio FIX): términos de uso del Sistema de Información Económica (SIE).
  Cita "Fuente: Banco de México, SIE".

Este dataset no representa una postura oficial del INEGI ni de Banco de México.

## Código

El código del repositorio que genera este dataset se rige por su propia licencia (ver el repositorio).
"""

README = """# {titulo}

**Versión {version}** · Fecha de corte de los datos: **{corte}** · Licencia: **CC BY 4.0** · Repositorio: {repo}

Datos limpios, validados y trazables sobre el comercio al por menor en Colima, México: series mensuales
de la EMEC (INEGI) con factores macroeconómicos (INPC, TIIE, tipo de cambio) y la estructura espacial
del comercio a partir del DENUE. Cada fila incluye su linaje hasta el archivo crudo de origen.

| Archivo | Contenido |
|---|---|
{tablas}

- `diccionario_datos.csv`: qué significa cada columna.
- `datapackage.json`: metadatos estándar (Frictionless Data).
- `ESTADISTICAS.md`: filas, cobertura y faltantes.
- `SHA256SUMS.txt`: verifica la descarga con `sha256sum -c SHA256SUMS.txt`.
- Ficha técnica completa (Datasheet for Datasets): `E3/e3/docs/E3/datasheet.md` en el repositorio.

## Cómo citar

Ver `CITATION.cff`. Cita también a las fuentes: "Fuente: INEGI, EMEC, INPC y DENUE; Banco de México, SIE".
"""

CITATION = """cff-version: 1.2.0
message: "Si usas este dataset, cítalo así. Cita también a INEGI y Banco de México como fuentes."
type: dataset
title: "{titulo}"
version: "{version}"
date-released: "{fecha}"
license: CC-BY-4.0
repository-code: "{repo}"
authors:
{autores}keywords:
  - comercio al por menor
  - Colima
  - INEGI
  - DENUE
"""


def _demo(tmp: Path) -> Path:
    """Corre E1 y E2 con datos sintéticos en una raíz temporal con la misma estructura."""
    for rel in ["E1/e1", "E2/e2"]:
        (tmp / rel / "data").mkdir(parents=True, exist_ok=True)
    codigo_e1 = ("import sys,pathlib; sys.path.insert(0,'E1/e1'); from src.demo_datos import generar; "
                 "from src import pipeline; t=pathlib.Path(sys.argv[1]); "
                 "pipeline.correr(generar(t/'b1'), t/'E1/e1/data')")
    codigo_e2 = ("import sys,pathlib; sys.path.insert(0,'E2/e2'); from src.demo_denue import generar; "
                 "from src import geo; t=pathlib.Path(sys.argv[1]); "
                 "geo.correr(generar(t/'b2'), t/'E2/e2/data', t/'img')")
    for c in (codigo_e1, codigo_e2):
        subprocess.run([sys.executable, "-W", "ignore", "-c", c, str(tmp)], cwd=RAIZ, check=True)
    return tmp


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", default="1.0.0")
    ap.add_argument("--demo", action="store_true", help="publicar datos SINTÉTICOS en una carpeta temporal")
    a = ap.parse_args()
    try:
        if a.demo:
            tmp = Path(tempfile.mkdtemp(prefix="publicar_demo_"))
            r = publicar(a.version + "-demo", _demo(tmp), tmp / "dataset", tmp / "dist")
            print(f"Demo publicada en {tmp / 'dataset'}")
        else:
            r = publicar(a.version)
    except (FileNotFoundError, RuntimeError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    print(json.dumps(r, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
