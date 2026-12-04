# Ficha de entrega técnica — E4 (cierre y Demo Day)

| Campo | Valor |
|---|---|
| Proyecto | Observatorio del Comercio al por Menor en Colima (OCMC) |
| Repositorio | https://github.com/XFNeons/observatorio-comercio-colima |
| Tag | `e4` (antes del viernes 4 de diciembre de 2026, 23:59) |
| Integrantes | Andrik Huemanc García Morales `[agregar resto del equipo]` |
| Ponderación | 15 % de la Unidad 4 |

## 1. Entregables

| Entregable | Dónde |
|---|---|
| **Reporte técnico ejecutivo** | [`docs/reporte-final.pdf`](../../../../docs/reporte-final.pdf) (20 páginas): arquitectura, fuentes y ética, calidad, linaje, optimización, resultados analíticos, dataset, **manual de reproducción y operación** (sección 10), PSP, **modelo de negocio y sostenibilidad** (sección 12), **relatoría final de aprendizaje** (sección 13), declarativa de IA y 15 referencias IEEE |
| Presentación del pitch | [Pitch Demo Day](https://claude.ai/artifact/NreuARAjSAAR1w827vXejV) (10 diapositivas; se exporta a PDF o PowerPoint) |
| Guion de 7 minutos, demostración y preguntas probables | [`pitch.md`](pitch.md) |
| Respuestas a las tres preguntas analíticas | `E4/e4/src/analisis.py` → `E4/e4/data/{pronostico.csv, backtest.csv, resultados.json}` y `img/` |
| Generador del reporte | `E4/e4/src/reporte.py` (datos del equipo en `reporte_config.json`) |

## 2. Resultados (corte del 2 de diciembre de 2026)

| Pregunta | Respuesta |
|---|---|
| E1 · Pronóstico | Diciembre de 2026: índice 144.5 (intervalo 80 %: 140.4–148.8), +3.6 % real anual. Modelo: ingenuo estacional con deriva, **MAPE 1.89 %** en 43 orígenes × 6 horizontes (línea base 2.68 %; meta < 5 %) |
| E2 · Factores | Temporada: diciembre +26 %, febrero −9 % sobre el mes promedio. TIIE alta → crecimiento 2.4 % vs 5.3 % con TIIE baja (ANOVA p < 0.001, sin interacción). Regresión Newey-West: −0.68 pp por punto de TIIE (p = 0.005) |
| E3 · Región | Crecimiento sin diferencia significativa entre Colima, Jalisco, Michoacán y Nayarit (Kruskal-Wallis p = 0.77; correlaciones 0.81–0.89). Colima: menor volatilidad, mayor crecimiento en los últimos 12 meses (3.6 %) y menor avance desde 2019 (+17.8 %) |

## 3. Automatización

El workflow semanal `captura-bronce.yml` ahora corre las pruebas de E4 y regenera el pronóstico después del pipeline, y guarda `E4/e4/data` y las figuras en el mismo commit.

## 4. Cómo reproducir

```bash
cd E4/e4
python -m unittest discover -s tests -v   # 5 pruebas
python -m src.analisis                    # pronóstico, ANOVA, regresión, comparación regional y figuras
cd ../..
pip install reportlab
python E4/e4/src/reporte.py               # regenera docs/reporte-final.pdf
```

## 5. Pendientes

1. Portada con logos SEP/TecNM/ITC: guardar la imagen como `E4/e4/docs/E4/portada.png` y regenerar el reporte.
2. Integrantes y entrevista de campo en `reporte_config.json` (campo `entrevista`) y regenerar.
