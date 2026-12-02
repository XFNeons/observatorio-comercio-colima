# Datasheet for Datasets — Observatorio del Comercio al por Menor en Colima

Ficha técnica según el formato *Datasheets for Datasets* (Gebru et al., 2021, *Communications of the ACM* 64(12)).
Versión del dataset: **1.0.1** · Fecha de corte: **2026-12-02** · Licencia: **CC BY 4.0**
Descarga: Release [`dataset-v1.0.1`](https://github.com/XFNeons/observatorio-comercio-colima/releases/tag/dataset-v1.0.1) del repositorio https://github.com/XFNeons/observatorio-comercio-colima (archivo `ocmc-comercio-menor-colima-v1.0.1.zip`) o la carpeta `E3/e3/dataset/`.

Los números entre corchetes se copian de `E3/e3/dataset/ESTADISTICAS.md`, que se genera automáticamente al publicar.

---

## 1. Motivación

**¿Para qué se creó el dataset?**
Para responder la pregunta detonadora del observatorio: *¿cómo se comportarán los ingresos del comercio al por menor en Colima en los próximos seis meses, qué factores los explican y en qué se diferencia Colima de sus estados vecinos?*
No existía una tabla única, limpia y actualizada que reuniera las series del comercio minorista estatal (EMEC), los factores macroeconómicos (inflación, tasa de interés, tipo de cambio) y la estructura espacial del comercio (DENUE) para Colima.

**¿Quién lo creó y en nombre de quién?**
Estudiantes de Ingeniería Informática del Instituto Tecnológico de Colima (TecNM), como proyecto integrador de la materia de Ingeniería de Datos: Andrik H. García Morales `[agregar equipo]`. No tiene relación oficial con INEGI ni con Banco de México.

**¿Quién lo financió?**
Nadie. Es un proyecto académico que usa datos públicos e infraestructura gratuita (GitHub Actions).

---

## 2. Composición

**¿Qué representan las instancias?**

| Tabla | Una fila es… | Filas |
|---|---|---|
| `panel_colima_mensual.csv` | un mes en Colima (2015-01 a 2026-12) | 144 |
| `panel_entidades.csv` | un mes en una entidad (Colima, Jalisco, Michoacán, Nayarit) | 564 |
| `comercio_municipios.csv` / `.geojson` | un municipio de Colima | 10 |
| `comercio_hexagonos.geojson` | un hexágono de 1 km de lado con al menos un establecimiento | 182 (38 con conteo suprimido) |
| `comparativo_estados.csv` | una entidad federativa | 4 |
| `linaje_series.csv`, `linaje_geo.csv` | una celda o un establecimiento de origen de una fila de Oro | 3,318 y 28,748 |

**¿Es una muestra o la población completa?**
- Las series de la EMEC son **estimaciones de una encuesta por muestreo** de INEGI. Cubren empresas comerciales formales; no son un censo.
- El DENUE es un **directorio** que pretende cubrir todos los establecimientos fijos y semifijos. En la práctica subrepresenta al comercio informal y ambulante.
- La TIIE, el tipo de cambio y el INPC son **indicadores oficiales completos**.

**¿Qué contiene cada instancia?**
Valores numéricos (índices base 2018=100, porcentajes, conteos, distancias), variables derivadas (crecimientos anuales, escalamientos Min-Max y Z-score, categorías discretizadas) y columnas de linaje (`id_fila_oro`, `fecha_ingesta`, `archivos_bronce`). Cada columna está descrita en `diccionario_datos.csv` y en `datapackage.json`.

**¿Hay etiquetas u objetivos?**
La variable a pronosticar es `ingresos_colima`. La columna `conjunto` separa `entrenamiento` de `prueba` (los últimos 12 meses).

**¿Falta información?** Sí, y se documenta:
- Los **meses más recientes** de la EMEC aún no publicados quedan vacíos; no se imputan.
- Los **huecos interiores** se imputaron. El método de cada celda está en `linaje_series.csv` (`metodo`): interpolación lineal en huecos de hasta 3 meses, estacional escalada en huecos más largos.
- En `panel_entidades`, `personal` y `remuneraciones` solo existen para Colima.
- Los **hexágonos con menos de 3 establecimientos** tienen el conteo suprimido (`suprimido = true`).

**¿Hay relaciones explícitas entre instancias?**
Sí: `id_fila_oro` une cada tabla con su linaje, y el linaje apunta a `id_bronce` (archivo crudo + periodo o CLEE) con su SHA-256.

**¿Hay errores, ruido o redundancias?**
- Las cifras de la EMEC son **preliminares y se revisan**. El dataset usa la captura más reciente y registra los conflictos de revisión.
- Los atípicos de un solo mes (picos de ida y vuelta) se reemplazaron por interpolación; el valor original sigue en la capa Plata del repositorio.
- Los meses de **2020 (COVID-19) se conservan** aunque son extremos, porque son información real.
- El DENUE puede incluir negocios ya cerrados. La diferencia contra el conteo oficial está en `diferencia_pct`.

**¿Depende de recursos externos?**
No. El paquete es autocontenido. El linaje hacia Bronce requiere el repositorio, que es público y versionado.

**¿Contiene datos confidenciales o personales?**
No:
- No hay nombres, razones sociales, teléfonos, correos ni domicilios. Esos campos se eliminan al capturar el DENUE.
- No hay coordenadas de establecimientos individuales; solo agregados por municipio y hexágono.
- La CLEE de INEGI es una clave estadística pública que identifica establecimientos, no personas.

**¿Contiene datos que puedan ofender o que se refieran a subpoblaciones de personas?**
No. Las unidades son meses, entidades, municipios y establecimientos comerciales.

---

## 3. Proceso de recolección

**¿Cómo se obtuvieron los datos?**
Con extractores automáticos (`E0/src/extractor_bronce.py` y `E2/e2/src/extractor_denue.py`) que consumen **APIs oficiales**:

| Fuente | API | Frecuencia de captura | Desde |
|---|---|---|---|
| INEGI BIE (EMEC, INPC) | API de Indicadores v2.0, con token | semanal (lunes) | 2008 / 2015 |
| Banxico SIE (TIIE 28 días, tipo de cambio FIX) | SIE REST, con token en encabezado | semanal | 2015 |
| INEGI DENUE | API del DENUE (`BuscarAreaActEstr`, `Cuantificar`), con token | mensual | foto vigente |

**¿Qué mecanismos y validaciones se usaron?**
- GitHub Actions con calendario (cron) y ejecución manual.
- Revisión de `robots.txt`, User-Agent identificado, pausas y reintentos.
- Captura idempotente con SHA-256 y un manifiesto (`E0/data/bronze/_manifiesto.csv`) con la URL sin token, el código HTTP y la huella de cada archivo.

**¿Quién participó y cómo se le compensó?**
Solo el equipo de estudiantes; no hubo trabajo pagado ni *crowdsourcing*.

**¿En qué periodo se recolectó?**
La primera captura completa fue el 2 de diciembre de 2026, que también es la fecha de corte de esta versión. Los datos cubren periodos anteriores (series históricas de 2008 en adelante).

**¿Hubo revisión ética?**
Sí, la declaración `E2/e2/docs/etica-datos.md`: términos de uso, robots.txt, licencias, minimización, supresión y sesgos. No intervinieron personas como sujetos de estudio. La única persona consultada fue la de la entrevista de campo, que dio su consentimiento informado y no aparece en el dataset.

---

## 4. Preprocesamiento, limpieza y etiquetado

Arquitectura medallón: **Bronce** (crudo) → **Puerta de Calidad** (Pandera) → **Plata** → **Oro**.

1. **Integración**:
   - Dos esquemas JSON distintos se unen en un formato común.
   - Fechas `AAAA/MM` (INEGI) y `DD/MM/AAAA` (Banxico).
   - Texto a número, con comas de miles y `N/E`.
   - Datos diarios de Banxico a promedio mensual.
   - Revisiones resueltas por la captura más reciente.
2. **Puerta de Calidad**:
   - Esquema estricto, catálogos, rangos plausibles por variable y unicidad por serie y mes.
   - Linaje obligatorio: cada registro debe tener archivo de origen y fecha de ingesta.
   - En el DENUE: coordenadas dentro de Colima, sector 46 y municipio consistente.
   - Los registros que fallan van a **cuarentena con motivo**; nunca se borran.
3. **Faltantes**: se diagnostica el mecanismo (MCAR, MAR o estructural) y solo se imputan los huecos interiores.
4. **Atípicos**:
   - Z-score robusto (MAD) e IQR sobre la variación mensual sin estacionalidad, más Isolation Forest para atípicos multivariados.
   - Los picos aislados se reemplazan; los de 2020 se conservan.
5. **Escalamiento**: Min-Max y Z-score ajustados **solo con el periodo de entrenamiento**. Los parámetros están en `parametros_escalado.json`.
6. **Discretización y jerarquías**:
   - Temporada, nivel de TIIE, nivel de inflación y terciles de crecimiento.
   - Mes → trimestre → semestre → año; entidad → región → país; subsector → sector.
7. **Reducción**: agregación diaria a mensual, ventana desde 2015 y selección de variables por correlación (|r| ≥ 0.95).
8. **Geoespacial**: proyección EPSG:6372, hexágonos de 1 km y distancia al competidor más cercano del mismo subsector (haversine).

**¿Se conservaron los datos crudos?**
Sí, en `E0/data/bronze/` dentro del repositorio, con SHA-256. Del DENUE se eliminaron solo los campos de contacto e identificación personal.

**¿El software está disponible?**
Sí, en el mismo repositorio: `E1/e1/src`, `E2/e2/src` y `E3/e3/src`, con pruebas automáticas.

---

## 5. Usos

**Usos recomendados**
- Pronóstico de corto plazo del índice de ingresos del comercio al por menor en Colima (SARIMA(X), Holt-Winters, modelos de aprendizaje automático), usando `conjunto` para evaluar.
- Análisis de efecto de temporada, tasa de interés e inflación sobre el crecimiento de las ventas (ANOVA factorial).
- Comparación de la estructura del comercio entre Colima y estados vecinos (MANOVA, análisis discriminante).
- Diagnóstico territorial de concentración y competencia comercial por municipio y zona, como apoyo a cámaras empresariales y gobierno local.
- Enseñanza de ingeniería de datos: linaje, calidad de datos, imputación y datos geoespaciales.

**Usos NO recomendados**
- **Decisiones sobre un negocio individual** (crédito, fiscalización, cobranza, prospección): el dataset no tiene información de negocios concretos y no está hecho para eso.
- **Reidentificar o contactar establecimientos** combinando el dataset con otras fuentes.
- **Medir el comercio informal**: queda fuera de la EMEC y casi fuera del DENUE.
- **Tratar los pronósticos o índices como cifras oficiales** de INEGI o Banco de México.
- **Inferir aperturas o cierres de negocios** a partir de `pct_altas_recientes`: mide altas en el directorio, no nacimientos.
- **Comparar niveles absolutos entre estados**: los índices 2018=100 miden cambio, no tamaño. Para tamaño, usar los conteos del DENUE.
- **Usar los meses de prueba para ajustar modelos**: invalidaría la evaluación del pronóstico.

**¿Qué podría causar daño o un uso injusto?**
- Interpretar una zona sin establecimientos como "sin comercio" puede invisibilizar a colonias con comercio informal.
- Rankings de municipios sin normalizar por población o área favorecen a los municipios urbanos.

---

## 6. Distribución

- **Cómo:** GitHub Release `dataset-v<versión>` (ZIP con `SHA256SUMS.txt`) y la carpeta `E3/e3/dataset/` del repositorio.
- **Licencia:** **CC BY 4.0**. Además se conservan los términos de las fuentes: "Fuente: INEGI, <producto>" y "Fuente: Banco de México, SIE", sin presentar el trabajo como postura oficial.
- **Formato:** CSV (UTF-8, separador coma), GeoJSON (EPSG:4326) y metadatos Frictionless (`datapackage.json`).
- **Restricciones de exportación o regulatorias:** ninguna conocida.

## 7. Mantenimiento

- **Responsable:** el equipo del observatorio (andrikjack55@gmail.com). Los errores se reportan en *Issues* del repositorio.
- **Actualización:** las capas Plata y Oro se recalculan solas cada semana cuando hay datos nuevos. Se publica una **versión nueva** del dataset (versionado semántico) cuando cambian datos o esquema:
  - *mayor*: cambio de esquema
  - *menor*: nuevos meses o fuentes
  - *parche*: correcciones
- **Versiones anteriores:** quedan disponibles en los Releases anteriores.
- **Contribuciones:** por *pull request*. Las pruebas automáticas y la Puerta de Calidad deben pasar.
- **Vida útil:** el proyecto es académico. Si deja de mantenerse se indicará en el README y en el último Release.

---

*Fuente de datos: INEGI (EMEC, INPC, DENUE, Marco Geoestadístico); Banco de México (SIE). Este dataset no representa una postura oficial del INEGI ni de Banco de México.*
