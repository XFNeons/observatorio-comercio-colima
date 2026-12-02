# Benchmark del pipeline: antes vs. después

Generado por `E3/e3/src/benchmark.py` el 2026-11-30 13:44 · Python 3.13.18 · pandas 3.0.5 · pandera no disponible · 2 CPU · Linux-6.18.44-fc-v880-x86_64-with-glibc2.39

> ⚠️ Corrido SIN pandera real (entorno sin red, con un sustituto mínimo): los tiempos de la Puerta de Calidad no son representativos. Vuelve a generarlo con la acción **Benchmark E3** de GitHub Actions.

Datos: Bronce sintética con el mismo formato que las APIs reales. Repeticiones por medición: 7 (cada una en un proceso nuevo). Se reporta la mediana.

## 1. Tiempo y memoria

| Escenario | Métrica | Antes | Después | Mejora |
|---|---|---|---|---|
| 1_captura | Tiempo (s) | 0.83 | 0.71 | 14.1 % |
| 1_captura | Pico de memoria Python (MB) | 6.5 | 6.2 | 4.9 % |
| 1_captura | Memoria máxima del proceso (MB) | 166 | 165 | 0.7 % |
| 12_capturas_acumuladas | Tiempo (s) | 0.89 | 0.83 | 6.1 % |
| 12_capturas_acumuladas | Pico de memoria Python (MB) | 15.6 | 13.7 | 11.9 % |
| 12_capturas_acumuladas | Memoria máxima del proceso (MB) | 180 | 175 | 2.3 % |

## 2. Corrida incremental (Bronce sin cambios)

| Versión | Tiempo (s) | ¿Recalcula todo? |
|---|---|---|
| Antes | 0.91 | sí |
| Después | 0.00 | no (huella SHA-256 igual, reutiliza Plata y Oro) |

Mejora: **99.8 %**. En producción, la mayoría de las corridas semanales no traen datos nuevos (la EMEC es mensual).

## 3. Errores ante fallas en Bronce

| Falla inyectada | Antes | Después |
|---|---|---|
| `archivo_json_corrupto` | ❌ falla: JSONDecodeError: Expecting value: line 1 column 21 (char 20) | ✅ termina; 1852 válidos, 1 archivo(s) a cuarentena |
| `archivo_vacio` | ❌ falla: JSONDecodeError: Expecting value: line 1 column 1 (char 0) | ✅ termina; 1852 válidos, 1 archivo(s) a cuarentena |
| `raiz_json_inesperada` | ❌ falla: AttributeError: 'list' object has no attribute 'get' | ✅ termina; 1852 válidos, 1 archivo(s) a cuarentena |
| `serie_sin_observaciones` | ✅ termina; 1852 válidos, 0 archivo(s) a cuarentena | ✅ termina; 1852 válidos, 1 archivo(s) a cuarentena |
| `codificacion_invalida` | ❌ falla: JSONDecodeError: Expecting value: line 1 column 1 (char 0) | ✅ termina; 1852 válidos, 1 archivo(s) a cuarentena |

Corridas fallidas: **4 de 5 → 0 de 5** (100.0 % menos). Antes, un solo archivo dañado tiraba la corrida completa y no se actualizaba ninguna tabla.

## 4. Equivalencia de resultados

| Tabla | Antes vs. después |
|---|---|
| `plata/plata_largo.csv` | idéntico |
| `oro/panel_colima_mensual.csv` | idéntico |
| `oro/panel_entidades.csv` | idéntico |
| `oro/linaje_oro.csv` | idéntico (excepto `transformacion`: la etiqueta del crecimiento anual en panel_entidades decía 'limpieza' para el mes t; ahora dice 'crecimiento anual' (corrección)) |
| `cuarentena/cuarentena.csv` | idéntico |

Las optimizaciones no cambian ningún valor de Plata, Oro, linaje ni cuarentena.

![Benchmark](img/benchmark.png)
