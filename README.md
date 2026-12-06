# Observatorio del Comercio al por Menor en Colima

> **Rama `peluqueria`:** esta rama adapta el observatorio a una peluquería o salón de belleza: citas del negocio + competencia del DENUE (SCIAN 812110) + INPC. Todo está en [`peluqueria/`](peluqueria), y su guía es [`peluqueria/README.md`](peluqueria/README.md). Las entregas E0–E4 del comercio al por menor siguen intactas en `main` y en sus tags.


Proyecto integrador de **Ingeniería de Datos** · Instituto Tecnológico de Colima (TecNM)

**Pregunta detonadora:** ¿cómo se comportarán los ingresos del comercio al por menor en Colima en los próximos seis meses, qué factores los explican (temporada, tasas de interés, inflación, tipo de cambio) y en qué se diferencia Colima de sus estados vecinos?

## Arquitectura

```
GitHub Actions (cada lunes o manual)
  E0  extractor ético ──► BRONCE  E0/data/bronze/   JSON crudo: INEGI (EMEC), Banxico (TIIE, FIX, INPC), DENUE
  E1  integración ─► Puerta de Calidad (Pandera) ─► PLATA ─► limpieza ─► ORO   (+ cuarentena con motivo)
  E2  DENUE + GeoPandas ─► ORO geoespacial y mapas · linaje Oro → Bronce
  E3  benchmark antes/después · dataset publicado con licencia CC BY 4.0
  E4  pronóstico a 6 meses · ANOVA y regresión de factores · comparación regional
```

## Entregas

| Etapa | Carpeta | Ficha técnica | Tag |
|---|---|---|---|
| E0 · Propuesta y capa Bronce | [`E0/`](E0) | [`E0/docs/E0/ENTREGA.md`](E0/docs/E0/ENTREGA.md) | `e0` |
| E1 · Plata, Oro y Puerta de Calidad | [`E1/e1/`](E1/e1) | [`E1/e1/docs/E1/ENTREGA.md`](E1/e1/docs/E1/ENTREGA.md) | `e1` |
| E2 · Fuente geoespacial, linaje y ética | [`E2/e2/`](E2/e2) | [`E2/e2/docs/E2/ENTREGA.md`](E2/e2/docs/E2/ENTREGA.md) | `e2` |
| E3 · Optimización y dataset publicado | [`E3/e3/`](E3/e3) | [`E3/e3/docs/E3/ENTREGA.md`](E3/e3/docs/E3/ENTREGA.md) | `e3` |
| E4 · Cierre, pitch y reporte final | [`E4/e4/`](E4/e4) | [`E4/e4/docs/E4/ENTREGA.md`](E4/e4/docs/E4/ENTREGA.md) | `e4` |

- **Reporte técnico final (con manual de operación):** [`docs/reporte-final.pdf`](docs/reporte-final.pdf)
- Declaración de ética y legalidad: [`E2/e2/docs/etica-datos.md`](E2/e2/docs/etica-datos.md)
- Datasheet del dataset: [`E3/e3/docs/E3/datasheet.md`](E3/e3/docs/E3/datasheet.md) · descarga en [Releases](../../releases)
- Benchmark: [`E3/e3/docs/E3/benchmark.md`](E3/e3/docs/E3/benchmark.md)
- Tablero (Streamlit): [`tablero/`](tablero)

## Datos actuales (corrida del 2 de diciembre de 2026)

- **EMEC**: 6 series mensuales, de 2008-01 a 2026-09. Ingresos, personal y remuneración media de Colima, más los ingresos de Jalisco, Michoacán y Nayarit.
- **Banxico**: TIIE a 28 días, tipo de cambio FIX e INPC, desde 2015.
- **DENUE**: 14,401 establecimientos de comercio al por menor en los 10 municipios de Colima.
- **Pronóstico**: diciembre de 2026 en 144.5 (+3.6 % real anual), con error medio de 1.89 % a seis meses.
- **Puerta de Calidad**: 100 % de aprobación. Cada fila de Oro es rastreable hasta su archivo Bronce.

![Densidad del comercio al por menor](E2/e2/docs/E2/img/mapa_densidad_hexagonos.png)

## Cómo ejecutarlo

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .\.venv\Scripts\Activate.ps1
pip install -r E0/requirements.txt -r E1/e1/requirements.txt -r E2/e2/requirements.txt -r tablero/requirements.txt
streamlit run tablero/app.py
```

Para la captura se necesitan los secrets `INEGI_TOKEN`, `BANXICO_TOKEN` y `DENUE_TOKEN` (ver `E0/docs/E0/ENTREGA.md`).

## Equipo

Andrik Huemanc García Morales · *(agregar integrantes)*

*Fuente de datos: INEGI (EMEC, DENUE) y Banco de México (SIE). Este proyecto no representa una postura oficial de esas instituciones.*
