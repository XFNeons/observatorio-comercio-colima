# Ficha de entrega técnica — E3

| Campo | Valor |
|---|---|
| Proyecto | Observatorio del Comercio al por Menor en Colima (OCMC) |
| Repositorio | https://github.com/XFNeons/E0 (carpeta `E3/e3/`) |
| Tag | `e3` |
| Fecha de entrega | `[AAAA-MM-DD]` |
| Integrantes | Andrik H. García Morales `[agregar resto del equipo]` |
| Corrida del benchmark | `[URL de la acción "Benchmark E3"]` |
| Release del dataset | `[URL del Release dataset-v1.0.0]` |

## 1. Optimización medida del pipeline

**Método.** Guardamos una copia congelada del pipeline tal como estaba en E2 (`E3/e3/linea_base/`, el "antes") y optimizamos el pipeline real (`E1/e1/src/`, el "después"). `E3/e3/src/benchmark.py` corre ambas versiones:
- con los mismos datos;
- en procesos separados;
- con N repeticiones, reportando la mediana;
- y comprueba que las salidas sean iguales.

### Optimizaciones aplicadas

| # | Cambio | Archivo | Qué mejora |
|---|---|---|---|
| 1 | Lectura de Bronce por listas de columnas y un solo DataFrame; columnas repetidas como `category` | `integracion.leer_bronce` | Memoria y tiempo de lectura |
| 2 | Un archivo Bronce corrupto, vacío o con otra estructura ya no detiene la corrida: se aísla en `cuarentena/archivos_bronce_invalidos.csv` con su motivo | `integracion.leer_bronce`, `pipeline.correr` | **Errores** |
| 3 | Linaje vectorizado: producto cruzado y aritmética de meses en lugar de `iterrows` y `DateOffset` fila por fila; identificadores calculados una vez por llave única | `linaje._celdas_*`, `_restar_meses`, `_ids` | Tiempo |
| 4 | Resolución de revisiones: el texto de conflictos solo se arma para las llaves en conflicto | `integracion.resolver_revisiones` | Tiempo con muchas capturas |
| 5 | **Corrida incremental**: huella SHA-256 de Bronce y del código; si no cambió, se reutilizan Plata y Oro (`--forzar` para recalcular) | `pipeline.huella_entrada`, `pipeline.correr` | Tiempo de las corridas semanales sin datos nuevos |
| 6 | Corrección: etiqueta `transformacion` del crecimiento anual en el linaje de `panel_entidades` | `linaje._celdas_entidades` | Exactitud del linaje |

### Resultados

Están en **[`benchmark.md`](benchmark.md)**, con `benchmark.json` y la gráfica `img/benchmark.png`.

> La versión que está ahora en el repo se generó en un entorno sin pandera real (los tiempos de la Puerta de Calidad no son representativos). **Antes de entregar**, corre la acción **Benchmark E3** en GitHub Actions: reemplaza los archivos con los números oficiales y copia la tabla de abajo.

| Métrica | Antes | Después | Mejora |
|---|---|---|---|
| Tiempo, 1 captura (s) | `[ ]` | `[ ]` | `[ ]` |
| Tiempo, 12 capturas acumuladas (s) | `[ ]` | `[ ]` | `[ ]` |
| Pico de memoria Python, 12 capturas (MB) | `[ ]` | `[ ]` | `[ ]` |
| Tiempo de corrida sin cambios en Bronce (s) | `[ ]` | `[ ]` | `[ ]` |
| Corridas fallidas ante 5 fallas en Bronce | `[ ]` | `[ ]` | `[ ]` |
| ¿Mismos resultados en Plata y Oro? | — | `[ ]` | — |

Resultados preliminares (entorno de desarrollo):
- tiempo: −14 % con 1 captura y −6 % con 12;
- memoria: −12 % con 12 capturas;
- corrida sin cambios: −99.8 %;
- corridas fallidas: de 4 de 5 a 0 de 5;
- salidas idénticas.

## 2. Publicación del dataset

| Entregable | Dónde |
|---|---|
| Dataset limpio | `E3/e3/dataset/datos/` y Release `dataset-v1.0.0` (ZIP) |
| Licencia abierta | **CC BY 4.0**, en `E3/e3/dataset/LICENSE.md` (más los términos de INEGI y Banxico) |
| Metadatos estándar | `datapackage.json` (Frictionless Data), `CITATION.cff` |
| Diccionario de datos | `diccionario_datos.csv` |
| Integridad | `SHA256SUMS.txt` |
| **Datasheet for Datasets** | [`datasheet.md`](datasheet.md): motivación, composición, recolección, preprocesamiento, usos recomendados y no recomendados, distribución, mantenimiento |

`E3/e3/src/publicar.py` arma el paquete y **detiene la publicación** si encuentra:
- columnas personales (nombre, teléfono, correo, domicilio);
- coordenadas de establecimientos;
- hexágonos visibles con menos de 3 establecimientos.

Del linaje geográfico publicado quita las filas de los hexágonos suprimidos, porque contarlas revelaría el conteo.

## 3. Pruebas

| Suite | Pruebas |
|---|---|
| `E1/e1/tests` | 19, incluidas la caché incremental y el archivo corrupto |
| `E2/e2/tests` | 10 |
| `E3/e3/tests` | 6: archivos obligatorios, licencia en metadatos, SHA-256 verificable, diccionario completo, ZIP, bloqueo por privacidad |

## 4. Cómo reproducir

```bash
pip install -r E1/e1/requirements.txt -r E2/e2/requirements.txt
python E3/e3/src/benchmark.py --repeticiones 7     # antes vs. después
python E3/e3/src/publicar.py --demo                # prueba de publicación con datos sintéticos
python E3/e3/src/publicar.py --version 1.0.0       # publicación real (requiere Oro con datos reales)
python -m unittest discover -s E3/e3/tests -v
```

En GitHub: **Actions → Benchmark E3 → Run workflow** y **Actions → Publicar dataset → Run workflow** (versión `1.0.0`). La segunda crea el Release con el ZIP.

## 5. Pendientes

1. Correr **Benchmark E3** en Actions y copiar la tabla oficial a §1.
2. Con datos reales en Oro (requiere los tokens y los IDs de E0), correr **Publicar dataset** y pegar la URL del Release.
3. Completar los `[ ]` de `datasheet.md` con los números de `dataset/ESTADISTICAS.md`.
