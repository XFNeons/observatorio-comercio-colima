# Observatorio de la Peluquería

Adaptación del Observatorio del Comercio al por Menor en Colima para **una peluquería o salón de belleza**.
Usa la misma arquitectura (Bronce → Puerta de Calidad → Plata → Oro, linaje y GitHub Actions) con dos fuentes:

| Fuente | Qué aporta | Capa Bronce |
|---|---|---|
| **Citas del negocio** (sistema de citas o Excel) | Demanda, ingresos, servicios, agenda, faltas, clientes | `peluqueria/data/bronce/citas/*.csv` |
| **INEGI, DENUE** (SCIAN 812110, salones y peluquerías) | Competencia alrededor del local y por municipio | `E0/data/bronze/denue/peluquerias_*` |
| **Banxico, INPC** (ya capturado por el observatorio) | Ingresos y ticket en pesos reales | `E0/data/bronze/banxico/inpc_general_nacional` |

> Los datos actuales son **de ejemplo (ficticios)**: 4 años de citas generadas con
> `generar_ejemplo.py`, con temporadas, quincenas, faltas y errores de captura realistas.
> Se cambian por los reales sin tocar código (ver «Usar tus datos»).

## Qué responde

1. **¿Cuánto voy a vender?** Pronóstico de citas e ingresos a 6 meses con rango probable. Se prueban tres modelos con validación de origen móvil y se queda el que menos se equivoca.
2. **¿Cuándo se llena y cuánta gente necesito?** Ocupación de sillas por día y hora, y personal recomendado por turno para el próximo mes.
3. **¿Qué mueve mi demanda?** Temporada (mes), día de la semana, efecto quincena (prueba de Mann-Whitney), citas que no llegan por canal (chi-cuadrada) y si mis precios le ganan a la inflación.
4. **¿Cuánta competencia tengo?** Salones a menos de 500 m y 1 km, por municipio, aperturas recientes y mapa por celdas (sin puntos individuales).
5. **¿Qué hago?** Recomendaciones automáticas en lenguaje sencillo.

![Ocupación por día y hora](docs/img/ocupacion_dia_hora.png)

## Usar tus datos

0. Para pasar una libreta a Excel usa `plantilla/plantilla_citas_peluqueria.xlsx`: trae listas desplegables,
   validación de fechas, horas y montos, y una hoja de instrucciones.
1. Edita `config/negocio.json`: nombre, ubicación (latitud y longitud del local), sillas, personal, horario, servicios con precio y duración.
2. Exporta tus citas como **Excel (.xlsx) o CSV**. No hace falta renombrar columnas: se reconocen nombres comunes
   (Folio, Total, Importe, Concepto, Barbero, Forma de pago…) y, si alguno no se reconoce, se agrega en
   `negocio.json → mapeo_columnas`. Obligatorias: fecha, hora, servicio y precio; las demás se llenan con
   `valores_por_defecto` (por ejemplo, todo cuenta como «atendida» si solo anotas lo cobrado). Si la columna de
   cliente trae nombres, se cambian por un código, pero quítalos del archivo antes de subirlo. Columnas de la plantilla:

   | Columna | Ejemplo | Nota |
   |---|---|---|
   | `id_cita` | 1001 | único por cita |
   | `fecha` | 2026-12-01 o 01/12/2026 | |
   | `hora_inicio` | 10:30 | |
   | `servicio` | Corte caballero | igual que en `negocio.json` (mayúsculas y acentos no importan) |
   | `estilista` | Estilista A | |
   | `cliente_id` | C-0001 | opcional; **nunca nombres ni teléfonos** |
   | `canal` | WhatsApp, Sin cita, Teléfono, Redes sociales | |
   | `estado` | atendida, cancelada, no_show | |
   | `precio`, `propina` | 150, 20 | se aceptan "$1,200.00" |
   | `metodo_pago` | efectivo, tarjeta, transferencia | vacío si no se atendió |

3. Borra `data/bronce/citas/ejemplo_*.csv` y pon tus archivos ahí. Pueden traslaparse: el pipeline quita las citas repetidas.
4. Súbelos a la rama `peluqueria` en GitHub: el workflow *Peluquería* corre solo. O localmente:

```bash
pip install -r peluqueria/tablero/requirements.txt
python -m peluqueria.src.pipeline        # Bronce → Puerta → Plata → Oro
python -m peluqueria.src.analisis        # pronóstico, patrones y recomendaciones
cd peluqueria/tablero; streamlit run app.py   # tablero (desde su carpeta toma el tema pastel)
```

Las citas con errores no se pierden: van a `data/cuarentena/cuarentena_citas.csv` con el motivo y el archivo y la fila de origen, para corregirlas.

## Puerta de Calidad

| Regla | Ejemplo que detecta |
|---|---|
| Servicio, estilista, canal, estado y pago dentro del catálogo | «Corte cabaero», «Estilista Z» |
| Fecha válida y no futura | 31/02/2025 |
| Cita dentro del horario y en día abierto | 21:30, un lunes cerrado |
| Precio no negativo y plausible para el servicio (0.4× a 2.5× el de lista) | −150, 15000 en un tinte |
| Atendida con método de pago; propina no mayor que el precio | |
| `id_cita` único (si dos exportaciones dicen cosas distintas, ambas van a cuarentena) | |
| Linaje: archivo Bronce y SHA-256 en cada cita | |

Antes de la Puerta se corrige solo el formato, de forma documentada: `$` y comas en precios, fechas dd/mm/aaaa, mayúsculas y espacios en servicios. También se quitan las citas repetidas por traslape de exportaciones.

## Estructura

```
peluqueria/
  config/negocio.json         parámetros del negocio
  plantilla/citas_plantilla.csv
  src/generar_ejemplo.py      datos sintéticos
  src/denue.py                captura DENUE 812110 (reutiliza el extractor ético de E2)
  src/calidad.py              Puerta de Calidad (Pandera) y cuarentena
  src/lectura.py              lee CSV y Excel, reconoce columnas y seudonimiza clientes
  src/pipeline.py             Bronce → Plata → Oro, INPC y linaje
  src/competencia.py          competencia agregada y supresión de celdas < 3
  src/analisis.py             pronóstico, patrones, personal y recomendaciones
  tablero/app.py              tablero Streamlit en lenguaje sencillo (textos.py traduce cada resultado)
  tests/                      19 pruebas
  data/{bronce,plata,oro,cuarentena,reportes}
```

## Privacidad

- Las citas se guardan con un identificador seudónimo de cliente; el sistema no tiene campos para nombres, teléfonos ni correos.
- El tablero y Oro solo muestran agregados de clientes (recurrencia, visitas), nunca citas por persona.
- Del DENUE se eliminan nombre, razón social, contacto y domicilio antes de guardar. La competencia se publica por anillos, municipios y celdas de ~550 m con al menos 3 establecimientos.
- Si el repositorio es público, considera hacerlo privado antes de subir citas reales: aunque son seudónimas, revelan los ingresos del negocio.
