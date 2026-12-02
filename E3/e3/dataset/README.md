# Observatorio del Comercio al por Menor en Colima — dataset curado

**Versión 1.0.1** · Fecha de corte de los datos: **2026-12-02** · Licencia: **CC BY 4.0** · Repositorio: https://github.com/XFNeons/observatorio-comercio-colima

Datos limpios, validados y trazables sobre el comercio al por menor en Colima, México: series mensuales
de la EMEC (INEGI) con factores macroeconómicos (INPC, TIIE, tipo de cambio) y la estructura espacial
del comercio a partir del DENUE. Cada fila incluye su linaje hasta el archivo crudo de origen.

| Archivo | Contenido |
|---|---|
| `datos/panel_colima_mensual.csv` | Panel mensual de Colima: ingresos, personal y remuneraciones del comercio al por menor (EMEC, índice 2018=100), INPC, TIIE y tipo de cambio; con variables escaladas, discretizadas y jerarquía de tiempo. Insumo de pronóstico (E1) y experimento factorial (E2). |
| `datos/panel_entidades.csv` | Panel mensual por entidad (Colima, Jalisco, Michoacán, Nayarit) para comparación multivariada. |
| `datos/linaje_series.csv` | Linaje celda por celda de los paneles: registro de Plata, archivo y periodo en Bronce, SHA-256 y fecha de ingesta. |
| `datos/parametros_escalado.json` | Mínimo, máximo, media y desviación usados en Min-Max y Z-score (periodo de entrenamiento). |
| `datos/comercio_municipios.csv` | Indicadores del comercio al por menor por municipio de Colima a partir del DENUE. |
| `datos/comercio_hexagonos.geojson` | Densidad de establecimientos en hexágonos de 1 km de lado; celdas con menos de 3 suprimidas. |
| `datos/comparativo_estados.csv` | Estructura del comercio al por menor por estrato y subsector en 4 estados (DENUE, Cuantificar). |
| `datos/linaje_geo.csv` | Linaje de las tablas geográficas: fila de Oro -> CLEE -> archivo Bronce. |

- `diccionario_datos.csv`: qué significa cada columna.
- `datapackage.json`: metadatos estándar (Frictionless Data).
- `ESTADISTICAS.md`: filas, cobertura y faltantes.
- `SHA256SUMS.txt`: verifica la descarga con `sha256sum -c SHA256SUMS.txt`.
- Ficha técnica completa (Datasheet for Datasets): `E3/e3/docs/E3/datasheet.md` en el repositorio.

## Cómo citar

Ver `CITATION.cff`. Cita también a las fuentes: "Fuente: INEGI, EMEC, INPC y DENUE; Banco de México, SIE".
