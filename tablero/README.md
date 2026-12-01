# Tablero del observatorio

App de Streamlit que muestra la capa Oro del pipeline:
- **Ingresos y factores**: índice de ingresos del comercio al por menor de Colima y estados vecinos, diseño 2×2 de temporada × TIIE (pregunta E2), TIIE e inflación.
- **Comercio por municipio**: mapa de densidad en hexágonos (DENUE), establecimientos por municipio y estructura por tamaño frente a los estados vecinos.
- **Calidad de datos**: Puerta de Calidad, motivos de cuarentena, linaje y diagnóstico de faltantes.

## Cómo abrirlo

Desde la raíz del repo, con el entorno virtual activado:

```bash
pip install -r tablero/requirements.txt
streamlit run tablero/app.py
```

Se abre en el navegador en http://localhost:8501.

## De dónde salen los datos

1. **Reales**: `E1/e1/data/oro/` y `E2/e2/data/oro/`, que escribe el workflow de GitHub Actions. Tras un `git pull`, el tablero se actualiza solo.
2. **Demostración**: si aún no hay datos reales, usa `data_demo/`. El botón **Generar datos de demostración** de la barra lateral los crea (equivale a `python -m src.pipeline --demo` en E1 y `python -m src.geo --demo` en E2). Son datos **sintéticos**, y el tablero lo indica.

El mapa de hexágonos necesita las dependencias de E2 (GeoPandas).

*Fuente: INEGI (EMEC, INPC, DENUE) y Banco de México (SIE). No representa una postura oficial de esas instituciones.*
