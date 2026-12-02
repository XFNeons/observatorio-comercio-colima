# Relatoría de etapa — E2: fuente geoespacial, linaje y ética

**Proyecto:** Observatorio del Comercio al por Menor en Colima
**Periodo:** 23 de noviembre – 2 de diciembre de 2026
**Integrantes:** Andrik H. García Morales `[agregar]`

## 1. Qué nos propusimos

- Sumar una fuente que agregara una dimensión que las series de tiempo no tienen: **dónde** está el comercio y **cómo** se reparte por tamaño y giro.
- Poder responder, para cualquier cifra publicada, de qué archivo crudo salió y cuándo se descargó.
- Dejar por escrito las reglas éticas y legales del observatorio.

## 2. Qué hicimos

1. **Extractor del DENUE.**
   - Usa dos métodos de la API oficial: `Cuantificar`, que da conteos agregados, y `BuscarAreaActEstr`, que da los establecimientos del sector 46 por municipio, paginando de 1,000 en 1,000.
   - Antes de guardar en Bronce elimina nombre, razón social, contacto y domicilio.
   - Reutiliza el manifiesto, la revisión de robots.txt y los reintentos del extractor de E0.
2. **Puerta de Calidad del DENUE con Pandera.**
   - Reglas: CLEE único, coordenadas dentro de la parte continental de Colima, sector 46, estrato válido y clave municipal consistente con el municipio consultado.
   - Los duplicados exactos se separan y van a cuarentena con su motivo.
3. **GeoPandas.**
   - Proyección a EPSG:6372 para medir en metros.
   - Malla hexagonal de 1 km con supresión de celdas con menos de 3 establecimientos.
   - Unión espacial con el Marco Geoestadístico (opcional).
   - Distancia al competidor más cercano del mismo subsector, calculada con BallTree y haversine.
4. **Contraste entre fuentes.** Comparamos los puntos descargados contra el conteo oficial de `Cuantificar` en cada municipio.
5. **Linaje de punta a punta.** Plata y Oro llevan ahora el archivo Bronce, su SHA-256 y la fecha de ingesta, y hay un rastreador por línea de comandos.
6. **`docs/etica-datos.md`.** Términos de uso, robots.txt, licencias, privacidad, sesgos y usos no permitidos.

## 3. Decisiones y por qué

| Decisión | Alternativa | Razón |
|---|---|---|
| DENUE como fuente especializada | Redes sociales (YouTube, Reddit) | Se relaciona directamente con el sector y la región; las métricas de redes sobre comercio en Colima serían escasas y ruidosas |
| Eliminar campos personales en la captura | Guardarlos en Bronce y filtrarlos en Oro | El repositorio es público: lo que entra a Bronce se publica |
| Hexágonos de 1 km con supresión de celdas con menos de 3 establecimientos | Mapa de puntos | Un punto puede ser un domicilio particular; los hexágonos tienen área uniforme y vecindad simétrica |
| EPSG:6372 para cálculos | Grados (EPSG:4326) | Las áreas y distancias en grados no son comparables |
| Usar la captura más reciente del DENUE | Acumular todas | El DENUE es una foto del directorio, no una serie |
| Linaje por celda en un archivo aparte, más un resumen en cada fila | Solo una columna por fila | Una fila de Oro mezcla varias fuentes y rezagos (por ejemplo, el crecimiento anual usa t y t−12) |

## 4. Resultados

Corrida del 2 de diciembre de 2026 ([log](https://github.com/XFNeons/observatorio-comercio-colima/actions/runs/46936911051)):

- **14,401 establecimientos** de comercio al por menor en Colima pasaron la Puerta de Calidad. No hubo cuarentena ni duplicados, y el total coincide **exactamente** con el conteo oficial de `Cuantificar` en los 10 municipios.
- **Concentración**: Colima (3,698), Manzanillo (3,582), Tecomán (2,601) y Villa de Álvarez (2,366) suman el **85 %** del comercio del estado.
- **Tamaño**: el **89.3 %** son micronegocios (0 a 5 personas). La proporción es menor en la capital (85.1 %) y mayor en los municipios rurales (94–95 %). En Jalisco es 92.7 %, en Michoacán 95.8 % y en Nayarit 93.6 %.
- **Competencia**: la distancia mediana al competidor más cercano del mismo giro va de 37 m (Minatitlán) y 42 m (Manzanillo) a 65–66 m (Villa de Álvarez y Comala).
- **Altas recientes en el directorio** (últimos 24 meses): 6.1 % en Colima y 5.0 % en Villa de Álvarez, contra menos de 3 % en el resto.
- **Hexágonos de 1 km**: 182 con al menos un establecimiento. Se publican 144 y se suprimen 38 que tienen menos de 3. La celda más densa supera los 300 establecimientos por km², en el centro de Tecomán.
- **Linaje**: 28,802 filas que llevan de 192 filas de Oro hasta su CLEE y su archivo Bronce.

![Densidad de comercio](E2/img/mapa_densidad_hexagonos.png)

## 5. Problemas y soluciones

| Problema | Solución |
|---|---|
| La API del DENUE devuelve texto en lugar de una lista cuando no hay resultados | `_get_json` trata cualquier respuesta que no sea lista como página vacía |
| El mismo establecimiento aparecía dos veces | Duplicado exacto: se conserva el primero y la copia va a cuarentena |
| La consulta `Cuantificar` del DENUE tardaba más de 60 s y el workflow se detenía sin guardar nada | Tiempo de espera de 180 s, un estrato que falla no detiene a los demás, y el paso del DENUE ya no bloquea el resto del pipeline |

## 6. Aprendizajes

1. Un dato público no es lo mismo que un dato que debamos publicar: el DENUE trae nombres y teléfonos, y no los necesitamos.
2. Contrastar dos métodos de la misma fuente (puntos contra `Cuantificar`) es una prueba de calidad barata y muy convincente.
3. El tamaño de la celda cambia el mapa (MAUP), así que conviene publicar dos escalas: municipio y hexágono.

## 7. Objetivos de calidad (PSP)

| Objetivo | Meta | Resultado E2 |
|---|---|---|
| Ejecuciones de Actions en verde | ≥ 95 % | 100 % desde la corrección del DENUE |
| Filas de Oro con linaje completo | 100 % | 100 % (E1: 0 filas sin linaje; E2: 192 de 192) |
| Defectos encontrados antes del push | ≥ 70 % | 80 % (4 de 5; el tiempo de espera del DENUE apareció en producción) |

## 8. Siguiente etapa

Usar `comparativo_estados.csv` y los indicadores municipales como variables adicionales para la comparación multivariada de E3.
