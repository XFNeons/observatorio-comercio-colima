# Observatorio de la Peluquería · Trusted Data Lab

Proyecto integrador de **Ingeniería de Datos, Análisis Estadístico y Calidad en los Sistemas de Información**
(Instituto Tecnológico de Colima, 2026).

**Pregunta central:** ¿cuántas clientas y cuántos ingresos tendrá la peluquería en las próximas semanas, qué
los mueve (temporada, quincena, clima, precios) y cómo se compara con su competencia en Colima?

> Open-Meteo y NASA POWER se descartaron: su robots.txt prohíbe el acceso automatizado (evidencia en `docs/robots/`).

**Cliente:** una peluquería de Villa de Álvarez, Colima (con carta de consentimiento).
**Tablero público:** _pendiente de publicar en Streamlit Community Cloud_.

## Fuentes

| Fuente | Qué aporta | Captura |
|---|---|---|
| Libreta de citas de la peluquería (Excel) | Citas, servicios, ingresos, horas, faltas | Manual, al capturarla (`data/bronce/citas/`) |
| SMN-CONAGUA (servicio web) | Pronóstico diario por municipio: temperatura, lluvia, nubosidad | **Automática diaria** (GitHub Actions) |
| Banxico SIE | INPC general (pesos reales) | Automática diaria; se guarda solo si cambia |
| INEGI DENUE | Salones y peluquerías (SCIAN 812110) de los 10 municipios | Automática mensual |

## Estructura

```
config/        negocio.json (servicios, horario, ubicación) y fuentes.json
extractores/   base.py (extractor ético + bitácora), smn.py, banxico.py, denue.py, robots.py
pipeline/      bronce → puerta de calidad (pandera) → plata → oro; análisis de demanda
data/          bronce/ plata/ oro/ cuarentena/ reportes/
laboratorio/   notebooks de series de tiempo, experimento y análisis multivariado
tablero/       Streamlit
calidad/       registros PSP individuales y bitácora de captura
docs/          fichas de entrega E0–E4, relatorías, plan SQA, ética, auditoría
tests/         pruebas (pytest)
.github/       captura diaria e integración continua
```

## Cómo se ejecuta

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt -r tablero/requirements.txt
python -m extractores.smn                              # clima del día (SMN)
python -m pipeline                                     # bronce → plata → oro
python -m pipeline.analisis                            # pronóstico y recomendaciones
pytest --cov                                           # pruebas
cd tablero && streamlit run app.py                     # tablero
```

Secrets de GitHub: `BANXICO_TOKEN`, `DENUE_TOKEN`. Variable: `TDL_CONTACTO` (correo para el User-Agent).

Las citas actuales son **de ejemplo** hasta cargar la libreta real con `plantilla/plantilla_citas_peluqueria.xlsx`.
El observatorio anterior (comercio al por menor) está en la rama `comercio`.
