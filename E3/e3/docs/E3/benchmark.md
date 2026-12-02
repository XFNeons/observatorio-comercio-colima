# Benchmark del pipeline: antes vs. después

Generado por `E3/e3/src/benchmark.py` el 2026-12-02 19:20 · Python 3.12.16 · pandas 2.3.3 · pandera 0.36.0 · 4 CPU · Linux-7.0.0-1020-azure-x86_64-with-glibc2.43

Datos: Bronce sintética con el mismo formato que las APIs reales. Repeticiones por medición: 7 (cada una en un proceso nuevo). Se reporta la mediana.

## 1. Tiempo y memoria

| Escenario | Métrica | Antes | Después | Mejora |
|---|---|---|---|---|
| 1_captura | Tiempo (s) | 0.66 | 0.58 | 11.5 % |
| 1_captura | Pico de memoria Python (MB) | 6.6 | 8.7 | -31.5 % |
| 1_captura | Memoria máxima del proceso (MB) | 200 | 200 | -0.1 % |
| 12_capturas_acumuladas | Tiempo (s) | 0.74 | 0.70 | 5.7 % |
| 12_capturas_acumuladas | Pico de memoria Python (MB) | 19.2 | 26.3 | -36.7 % |
| 12_capturas_acumuladas | Memoria máxima del proceso (MB) | 212 | 219 | -3.2 % |

## 2. Corrida incremental (Bronce sin cambios)

| Versión | Tiempo (s) | ¿Recalcula todo? |
|---|---|---|
| Antes | 0.66 | sí |
| Después | 0.00 | no (huella SHA-256 igual, reutiliza Plata y Oro) |

Mejora: **99.7 %**. En producción, la mayoría de las corridas semanales no traen datos nuevos (la EMEC es mensual).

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
