"""Benchmark formal del pipeline E1: ANTES (copia congelada en E3/e3/linea_base) vs DESPUÉS
(E1/e1/src optimizado).

Mide, con los mismos datos de entrada y en procesos separados:
  1. Tiempo de ejecución   mediana de N repeticiones (y mínimo/máximo)
  2. Memoria               pico de memoria de Python (tracemalloc) y memoria máxima del proceso (RSS)
  3. Errores               corridas fallidas ante 5 tipos de fallas en Bronce; registros perdidos
  4. Equivalencia          las tablas de Plata y Oro de ambas versiones deben ser IGUALES
  5. Corrida incremental   segunda corrida sin cambios en Bronce (caché por huella SHA-256)

Uso (desde la raíz del repo):
    python E3/e3/src/benchmark.py                    # Bronce sintética, 5 repeticiones
    python E3/e3/src/benchmark.py --repeticiones 10
Escribe E3/e3/docs/E3/benchmark.json, benchmark.md e img/benchmark.png
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
E1 = RAIZ / "E1" / "e1"
E3 = RAIZ / "E3" / "e3"
DOCS = E3 / "docs" / "E3"
# Diferencias buscadas a propósito (correcciones), que se excluyen de la comparación y se reportan
DIFERENCIAS_INTENCIONALES = {
    "oro/linaje_oro.csv": (["transformacion"], "la etiqueta del crecimiento anual en panel_entidades decía "
                           "'limpieza' para el mes t; ahora dice 'crecimiento anual' (corrección)"),
}
TABLAS_EQUIVALENCIA = ["plata/plata_largo.csv", "oro/panel_colima_mensual.csv", "oro/panel_entidades.csv",
                       "oro/linaje_oro.csv", "cuarentena/cuarentena.csv"]


# ============================================================== proceso trabajador
def trabajador(version: str, bronce: str, salida: str, modo: str = "tiempo") -> None:
    """Corre UNA versión del pipeline en un proceso limpio e imprime sus métricas en JSON.
    modo='tiempo': sin instrumentación (tracemalloc hace a Python 2-4 veces más lento).
    modo='memoria': con tracemalloc para medir el pico de memoria asignada por Python."""
    import logging
    import resource
    import tracemalloc
    logging.disable(logging.CRITICAL)
    if version == "antes":
        sys.path.insert(0, str(E3))
        from linea_base import pipeline
    else:
        sys.path.insert(0, str(E1))
        from src import pipeline
    if modo == "memoria":
        tracemalloc.start()
    t0 = time.perf_counter()
    try:
        reporte = pipeline.correr(Path(bronce), Path(salida))
        ok, error = True, ""
    except Exception as e:  # noqa: BLE001 - el benchmark registra cualquier falla
        reporte, ok, error = {}, False, f"{type(e).__name__}: {e}"[:200]
    tiempo = time.perf_counter() - t0
    pico = tracemalloc.get_traced_memory()[1] if modo == "memoria" else 0
    rss_kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    puerta = reporte.get("puerta_de_calidad", {})
    print(json.dumps({
        "ok": ok, "error": error, "tiempo_s": tiempo, "pico_python_mb": pico / 2**20,
        "rss_max_mb": rss_kb / 1024 if sys.platform != "darwin" else rss_kb / 2**20,
        "registros_validos": puerta.get("registros_validos", 0),
        "registros_cuarentena": puerta.get("registros_en_cuarentena", 0),
        "archivos_invalidos": reporte.get("integracion", {}).get("archivos_bronce_invalidos", 0),
        "cache": bool(reporte.get("reutilizado_de_cache")),
    }))


def lanzar(version: str, bronce: Path, salida: Path, modo: str = "tiempo") -> dict:
    r = subprocess.run([sys.executable, "-W", "ignore", __file__, "--trabajador", version, str(bronce), str(salida), modo],
                       capture_output=True, text=True, env=os.environ.copy(), timeout=900)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except (IndexError, json.JSONDecodeError):
        return {"ok": False, "error": (r.stderr or "sin salida").strip().splitlines()[-1][:200]}


# ============================================================== datos de prueba
def bronce_sintetica(destino: Path, capturas: int = 1) -> Path:
    """Bronce sintética de E1; con capturas > 1 simula semanas de capturas acumuladas
    (lo que pasa en producción: el extractor agrega un archivo por semana cuando hay cambios)."""
    sys.path.insert(0, str(E1))
    from src.demo_datos import generar
    generar(destino)
    if capturas > 1:
        # Cada captura anterior difiere en sus 2 últimos valores (como las revisiones de cifras
        # preliminares del INEGI), así que ningún archivo es idéntico a otro.
        for archivo in list(destino.glob("inegi/*/*.json")):
            payload = json.loads(archivo.read_text(encoding="utf-8"))
            for k in range(1, capturas):
                obs = payload["Series"][0]["OBSERVATIONS"]
                for o in obs[-2:]:
                    try:
                        o["OBS_VALUE"] = f"{float(o['OBS_VALUE']) * (1 + 0.001 * k):.4f}"
                    except ValueError:
                        pass
                copia = archivo.with_name(f"2026-{1 + (k - 1) // 4:02d}-{1 + 7 * ((k - 1) % 4):02d}_131700.json")
                copia.write_text(json.dumps(payload), encoding="utf-8")
    return destino


FALLAS = {
    "archivo_json_corrupto": lambda b: (b / "banxico/tiie_28d/2026-11-23_131700.json").write_text('{"bmx": {"series": [', "utf-8"),
    "archivo_vacio": lambda b: (b / "inegi/inpc_general_nacional/2026-11-23_131700.json").write_text("", "utf-8"),
    "raiz_json_inesperada": lambda b: (b / "inegi/emec_menor_personal_colima/2026-11-23_131700.json").write_text("[1, 2, 3]", "utf-8"),
    "serie_sin_observaciones": lambda b: (b / "inegi/emec_menor_ingresos_nayarit/2026-11-23_131700.json").write_text(
        json.dumps({"Series": [{"OBSERVATIONS": []}]}), "utf-8"),
    "codificacion_invalida": lambda b: (b / "banxico/tipo_cambio_fix/2026-11-23_131700.json").write_bytes(b'\xff\xfe\x00{'),
}


# ============================================================== comparaciones
def comparar_salidas(a: Path, b: Path) -> dict:
    import pandas as pd
    resultado = {}
    for rel in TABLAS_EQUIVALENCIA:
        fa, fb = a / rel, b / rel
        if not (fa.exists() and fb.exists()):
            resultado[rel] = "falta en alguna versión"
            continue
        da, db = pd.read_csv(fa), pd.read_csv(fb)
        excluir, nota = DIFERENCIAS_INTENCIONALES.get(rel, ([], ""))
        excluir = ["corrida_utc", *excluir]
        da = da.drop(columns=[c for c in excluir if c in da])
        db = db.drop(columns=[c for c in excluir if c in db])
        if list(da.columns) != list(db.columns) or len(da) != len(db):
            resultado[rel] = f"distinto esquema o tamaño ({da.shape} vs {db.shape})"
            continue
        llaves = list(da.columns)
        da = da.sort_values(llaves, ignore_index=True)
        db = db.sort_values(llaves, ignore_index=True)
        try:
            pd.testing.assert_frame_equal(da, db, check_exact=False, rtol=1e-9, check_dtype=False)
            resultado[rel] = "idéntico" + (f" (excepto `{', '.join(excluir[1:])}`: {nota})" if nota else "")
        except AssertionError as e:
            resultado[rel] = "diferente: " + str(e).splitlines()[0][:120]
    return resultado


def medir(version: str, bronce: Path, reps: int, tmp: Path) -> dict:
    corridas = [lanzar(version, bronce, tmp / f"{version}_{bronce.name}_{i}") for i in range(reps)]
    buenas = [c for c in corridas if c.get("ok")]
    if not buenas:
        return {"ok": False, "error": corridas[0].get("error")}
    memoria = [lanzar(version, bronce, tmp / f"{version}_{bronce.name}_mem{i}", "memoria") for i in range(2)]
    t = [c["tiempo_s"] for c in buenas]
    return {"ok": True, "repeticiones": len(buenas), "tiempo_mediana_s": statistics.median(t),
            "tiempo_min_s": min(t), "tiempo_max_s": max(t),
            "pico_python_mb": statistics.median(c["pico_python_mb"] for c in memoria),
            "rss_max_mb": statistics.median(c["rss_max_mb"] for c in buenas)}


def mejora(antes: float, despues: float) -> str:
    return f"{100 * (antes - despues) / antes:.1f} %" if antes else "-"


# ============================================================== informe
def escribir_informe(res: dict) -> None:
    DOCS.mkdir(parents=True, exist_ok=True)
    (DOCS / "benchmark.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    L = ["# Benchmark del pipeline: antes vs. después", "",
         f"Generado por `E3/e3/src/benchmark.py` el {res['fecha']} · Python {res['entorno']['python']} · "
         f"pandas {res['entorno']['pandas']} · pandera {res['entorno']['pandera']} · "
         f"{res['entorno']['cpus']} CPU · {res['entorno']['sistema']}", "",
         *(["> ⚠️ Corrido SIN pandera real (entorno sin red, con un sustituto mínimo): los tiempos de la Puerta de "
            "Calidad no son representativos. Vuelve a generarlo con la acción **Benchmark E3** de GitHub Actions.", ""]
           if res["entorno"]["pandera"] == "no disponible" else []),
         f"Datos: Bronce sintética con el mismo formato que las APIs reales. Repeticiones por medición: {res['repeticiones']} "
         "(cada una en un proceso nuevo). Se reporta la mediana.", "",
         "## 1. Tiempo y memoria", "",
         "| Escenario | Métrica | Antes | Después | Mejora |", "|---|---|---|---|---|"]
    for esc, m in res["rendimiento"].items():
        a, d = m["antes"], m["despues"]
        if not (a.get("ok") and d.get("ok")):
            L.append(f"| {esc} | — | {a.get('error', 'ok')} | {d.get('error', 'ok')} | — |")
            continue
        L.append(f"| {esc} | Tiempo (s) | {a['tiempo_mediana_s']:.2f} | {d['tiempo_mediana_s']:.2f} | "
                 f"{mejora(a['tiempo_mediana_s'], d['tiempo_mediana_s'])} |")
        L.append(f"| {esc} | Pico de memoria Python (MB) | {a['pico_python_mb']:.1f} | {d['pico_python_mb']:.1f} | "
                 f"{mejora(a['pico_python_mb'], d['pico_python_mb'])} |")
        L.append(f"| {esc} | Memoria máxima del proceso (MB) | {a['rss_max_mb']:.0f} | {d['rss_max_mb']:.0f} | "
                 f"{mejora(a['rss_max_mb'], d['rss_max_mb'])} |")
    inc = res["incremental"]
    L += ["", "## 2. Corrida incremental (Bronce sin cambios)", "",
          "| Versión | Tiempo (s) | ¿Recalcula todo? |", "|---|---|---|",
          f"| Antes | {inc['antes_s']:.2f} | sí |",
          f"| Después | {inc['despues_s']:.2f} | no (huella SHA-256 igual, reutiliza Plata y Oro) |", "",
          f"Mejora: **{mejora(inc['antes_s'], inc['despues_s'])}**. En producción, la mayoría de las corridas "
          "semanales no traen datos nuevos (la EMEC es mensual).", "",
          "## 3. Errores ante fallas en Bronce", "",
          "| Falla inyectada | Antes | Después |", "|---|---|---|"]
    for f, m in res["robustez"].items():
        txt = lambda r: ("✅ termina; " + f"{r['registros_validos']} válidos, {r.get('archivos_invalidos', 0)} archivo(s) a cuarentena"
                         if r.get("ok") else "❌ falla: " + r.get("error", "")[:70].replace("|", "/"))
        L.append(f"| `{f}` | {txt(m['antes'])} | {txt(m['despues'])} |")
    rb = res["resumen_errores"]
    L += ["", f"Corridas fallidas: **{rb['fallidas_antes']} de {rb['escenarios']} → {rb['fallidas_despues']} de {rb['escenarios']}** "
          f"({mejora(rb['fallidas_antes'], rb['fallidas_despues']) if rb['fallidas_antes'] else '—'} menos). "
          "Antes, un solo archivo dañado tiraba la corrida completa y no se actualizaba ninguna tabla.", "",
          "## 4. Equivalencia de resultados", "", "| Tabla | Antes vs. después |", "|---|---|"]
    L += [f"| `{k}` | {v} |" for k, v in res["equivalencia"].items()]
    todas = all(v.startswith("idéntico") for v in res["equivalencia"].values())
    L += ["", ("Las optimizaciones no cambian ningún valor de Plata, Oro, linaje ni cuarentena."
               if todas else "⚠️ Hay diferencias: revisar antes de publicar."), "",
          "![Benchmark](img/benchmark.png)", ""]
    (DOCS / "benchmark.md").write_text("\n".join(L), encoding="utf-8")

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        escs = [e for e, m in res["rendimiento"].items() if m["antes"].get("ok") and m["despues"].get("ok")]
        fig, axs = plt.subplots(1, 3, figsize=(13, 3.8))
        for ax, (clave, titulo) in zip(axs[:2], [("tiempo_mediana_s", "Tiempo (s)"), ("pico_python_mb", "Pico de memoria Python (MB)")]):
            x = range(len(escs))
            ax.bar([i - .2 for i in x], [res["rendimiento"][e]["antes"][clave] for e in escs], .4, label="antes", color="#9aa5b1")
            ax.bar([i + .2 for i in x], [res["rendimiento"][e]["despues"][clave] for e in escs], .4, label="después", color="#2f6f9f")
            ax.set_xticks(list(x), escs, fontsize=8)
            ax.set_title(titulo)
            ax.legend()
        axs[2].bar(["antes", "después"], [rb["fallidas_antes"], rb["fallidas_despues"]], color=["#9aa5b1", "#2f6f9f"])
        axs[2].set_title(f"Corridas fallidas (de {rb['escenarios']} fallas)")
        fig.tight_layout()
        (DOCS / "img").mkdir(exist_ok=True)
        fig.savefig(DOCS / "img" / "benchmark.png", dpi=140)
    except ImportError:
        pass


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repeticiones", type=int, default=5)
    ap.add_argument("--trabajador", nargs=4, metavar=("VERSION", "BRONCE", "SALIDA", "MODO"), help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.trabajador:
        trabajador(*a.trabajador)
        return 0

    import pandas
    try:
        import pandera
        v_pandera = pandera.__version__
    except (ImportError, AttributeError):
        v_pandera = "no disponible"
    tmp = Path(tempfile.mkdtemp(prefix="bench_e3_"))
    res = {"fecha": time.strftime("%Y-%m-%d %H:%M"), "repeticiones": a.repeticiones,
           "entorno": {"python": platform.python_version(), "pandas": pandas.__version__, "pandera": v_pandera,
                       "cpus": os.cpu_count(), "sistema": platform.platform(terse=True)},
           "rendimiento": {}, "robustez": {}}

    for nombre, capturas in [("1_captura", 1), ("12_capturas_acumuladas", 12)]:
        bronce = bronce_sintetica(tmp / f"bronce_{nombre}", capturas)
        print(f"Midiendo {nombre}...", flush=True)
        res["rendimiento"][nombre] = {v: medir(v, bronce, a.repeticiones, tmp) for v in ("antes", "despues")}

    base = tmp / "bronce_1_captura"
    res["equivalencia"] = comparar_salidas(tmp / "antes_bronce_1_captura_0", tmp / "despues_bronce_1_captura_0")

    # Incremental: segunda corrida sobre la MISMA salida, sin cambios en Bronce
    t_antes = [lanzar("antes", base, tmp / "antes_bronce_1_captura_0")["tiempo_s"] for _ in range(a.repeticiones)]
    t_desp = [lanzar("despues", base, tmp / "despues_bronce_1_captura_0")["tiempo_s"] for _ in range(a.repeticiones)]
    res["incremental"] = {"antes_s": statistics.median(t_antes), "despues_s": statistics.median(t_desp)}

    for falla, aplicar in FALLAS.items():
        print(f"Falla: {falla}...", flush=True)
        b = tmp / f"bronce_{falla}"
        shutil.copytree(base, b)
        aplicar(b)
        res["robustez"][falla] = {v: lanzar(v, b, tmp / f"{v}_{falla}") for v in ("antes", "despues")}
    res["resumen_errores"] = {
        "escenarios": len(FALLAS),
        "fallidas_antes": sum(not m["antes"].get("ok") for m in res["robustez"].values()),
        "fallidas_despues": sum(not m["despues"].get("ok") for m in res["robustez"].values()),
    }
    escribir_informe(res)
    shutil.rmtree(tmp, ignore_errors=True)
    print((DOCS / "benchmark.md").read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
